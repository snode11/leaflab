from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
import torch

from experiments.ravd import evaluate, freeze, train, views
from tests.ravd._support import make_job, write_spec
from tests.ravd.test_train import StubStudent


def _checkpoint(config, path):
    torch.manual_seed(29)
    model = StubStudent(3, config["student_backbone"], config["pretrained_state_path"])
    torch.save({"model_state_dict": model.state_dict(), "epoch": 3}, path)
    return model.eval()


def _build_lock(root, config, checkpoint, *, label="v2"):
    frozen, unlock = root / "frozen.json", root / "TEST_UNLOCK.sha256"
    freeze.build_frozen(write_spec(root, config, checkpoint, label=label), frozen)
    freeze.write_unlock(frozen, unlock)
    return frozen, unlock


def _assert_denied(config, checkpoint, frozen, unlock, monkeypatch, reason, *, parse_manifest=False):
    manifest = Path(config["manifest_path"]).read_bytes()
    manifest_inputs = (manifest, manifest.decode("utf-8"))
    parsed, opened = [], []
    loads = json.loads

    def observe_parse(raw, *args, **kwargs):
        if raw in manifest_inputs:
            parsed.append(True)
            if not parse_manifest:
                pytest.fail("parsed test rows before the lock admitted the manifest")
        return loads(raw, *args, **kwargs)

    def forbid_image(path):
        opened.append(path)
        pytest.fail(f"opened a locked test image {path}")

    monkeypatch.setattr(json, "loads", observe_parse)
    monkeypatch.setattr(views, "load_oriented_rgb", forbid_image)
    with pytest.raises(PermissionError, match=reason):
        evaluate.evaluate_checkpoint(config, checkpoint, "test", frozen, unlock,
                                     device="cpu", num_workers=0, student_factory=StubStudent)
    assert parsed == ([True] if parse_manifest else [])
    assert opened == []
    assert not Path(config["output_dir"]).exists()


def test_failed_test_lock_cannot_reach_test_paths(tmp_path, monkeypatch):
    config = make_job(tmp_path)
    manifest_path = Path(config["manifest_path"])
    manifest = json.loads(manifest_path.read_text())
    for row in manifest["records"]:
        if row["split"] == "test":
            row["path"] = "missing-directory/forbidden.png"
    manifest_path.write_text(json.dumps(manifest))
    reads = []

    def forbidden(path):
        reads.append(path)
        raise AssertionError(f"opened a locked test image {path}")

    monkeypatch.setattr(views, "load_oriented_rgb", forbidden)
    frozen, unlock = tmp_path / "frozen.json", tmp_path / "TEST_UNLOCK.sha256"
    frozen.write_bytes(b'{"frozen": true}\n')
    missing = tmp_path / "absent"
    for config_path, unlock_path in ((None, None), (frozen, None), (None, unlock), (frozen, missing)):
        with pytest.raises(PermissionError):
            evaluate.evaluate_checkpoint(config, missing, "test", config_path, unlock_path,
                                         device="cpu", num_workers=0, student_factory=StubStudent)
    assert reads == [] and not Path(config["output_dir"]).exists()


@pytest.mark.parametrize(("fault", "reason"), [
    ("v1", "label v2"),
    ("run", "run_name"),
])
def test_unregistered_inputs_deny_access_before_parsing_manifest(tmp_path, monkeypatch, fault, reason):
    config = make_job(tmp_path)
    checkpoint = tmp_path / "selected.pt"
    _checkpoint(config, checkpoint)
    frozen, unlock = _build_lock(tmp_path, config, checkpoint, label="v1" if fault == "v1" else "v2")
    if fault == "run":
        config["run_name"] = "unregistered"
    _assert_denied(config, checkpoint, frozen, unlock, monkeypatch, reason)


def test_checkpoint_digest_registered_only_for_another_job_is_denied(tmp_path, monkeypatch):
    config = make_job(tmp_path)
    checkpoint = tmp_path / "selected.pt"
    _checkpoint(config, checkpoint)
    expected = tmp_path / "trial" / checkpoint.name
    expected.parent.mkdir()
    expected.write_bytes(b"trial checkpoint")
    spec_path = write_spec(tmp_path, config, expected)
    other = tmp_path / "other.json"
    other.write_text(json.dumps({**config, "run_name": "other"}))
    spec = json.loads(spec_path.read_bytes())
    spec["job_configs"].append(other.name)
    spec["test_checkpoints"].append({"config": other.name, "checkpoint": checkpoint.name})
    spec_path.write_text(json.dumps(spec))
    frozen, unlock = tmp_path / "frozen.json", tmp_path / "TEST_UNLOCK.sha256"
    freeze.build_frozen(spec_path, frozen)
    freeze.write_unlock(frozen, unlock)
    _assert_denied(config, checkpoint, frozen, unlock, monkeypatch, "checkpoint SHA256")


@pytest.mark.parametrize(("fault", "reason"), [
    ("format", "canonical"), ("schema", "schema"), ("dataset", "dataset"),
    ("ids", "test_ids_sha256"), ("code", "code SHA256"),
])
def test_matching_unlock_still_requires_registered_evidence(tmp_path, monkeypatch, fault, reason):
    config = make_job(tmp_path)
    checkpoint = tmp_path / "selected.pt"
    _checkpoint(config, checkpoint)
    frozen, unlock = _build_lock(tmp_path, config, checkpoint)
    obj, _ = freeze.load_frozen(frozen)
    if fault == "schema":
        obj.pop("schema")
    elif fault == "dataset":
        obj["datasets"].pop(config["dataset"])
    elif fault == "ids":
        obj["datasets"][config["dataset"]]["test_ids_sha256"] = hashlib.sha256(b"test-01\ntest-00\n").hexdigest()
    elif fault == "code":
        obj["code"]["files"]["evaluate.py"] = hashlib.sha256(b"other code").hexdigest()
        obj["code"]["sha256"] = train._json_sha256(obj["code"]["files"])
    raw = json.dumps(obj).encode() if fault == "format" else freeze.canonical_bytes(obj)
    frozen.write_bytes(raw)
    unlock.write_text(hashlib.sha256(raw).hexdigest() + "\n")
    _assert_denied(config, checkpoint, frozen, unlock, monkeypatch, reason, parse_manifest=fault == "ids")


def test_code_verification_uses_the_unlocked_frozen_file(tmp_path, monkeypatch):
    config = make_job(tmp_path)
    checkpoint = tmp_path / "selected.pt"
    _checkpoint(config, checkpoint)
    frozen, unlock = _build_lock(tmp_path, config, checkpoint)
    replacement, _ = freeze.load_frozen(frozen)
    replacement["selection_rules"] = {"other": True}
    verify = freeze.verify_frozen

    def replace_before_verify(path, **kwargs):
        frozen.write_bytes(freeze.canonical_bytes(replacement))
        return verify(path, **kwargs)

    monkeypatch.setattr(freeze, "verify_frozen", replace_before_verify)
    _assert_denied(config, checkpoint, frozen, unlock, monkeypatch, "frozen config SHA256")


def test_evaluation_consumes_the_checkpoint_and_manifest_bytes_it_hashed(tmp_path, monkeypatch):
    config = make_job(tmp_path)
    checkpoint = tmp_path / "selected.pt"
    _checkpoint(config, checkpoint)
    frozen, unlock = _build_lock(tmp_path, config, checkpoint)
    checkpoint_digest = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    verify = freeze.verify_frozen

    def replace_inputs_after_verify(path, **kwargs):
        report = verify(path, **kwargs)
        assert report["ok"]
        checkpoint.write_bytes(b"replacement")
        Path(config["manifest_path"]).write_bytes(b"{}")
        return report

    monkeypatch.setattr(freeze, "verify_frozen", replace_inputs_after_verify)
    metrics = evaluate.evaluate_checkpoint(config, checkpoint, "test", frozen, unlock,
                                           device="cpu", num_workers=0, student_factory=StubStudent)
    assert metrics["checkpoint_sha256"] == checkpoint_digest
    path = Path(config["output_dir"]) / config["run_name"] / "test_predictions_selected.npz"
    with np.load(path, allow_pickle=False) as predictions:
        np.testing.assert_array_equal(predictions["image_ids"], ["test-00", "test-01"])


@pytest.mark.parametrize("split", ["val", "test"])
def test_checkpoint_predictions_and_metrics_follow_the_manifest(tmp_path, split):
    config = make_job(tmp_path, n_val=4, n_test=2)
    checkpoint = tmp_path / "selected.pt"
    model = _checkpoint(config, checkpoint)
    for key in ("teacher_global_cache", "teacher_view_cache", "formal_head_path", "pretrained_state_path"):
        Path(config[key]).unlink()
    reads = []
    manifest = json.loads(Path(config["manifest_path"]).read_text())
    for row in manifest["records"]:
        if row["split"] != split:
            row["path"] = "missing-directory/excluded.png"
    Path(config["manifest_path"]).write_text(json.dumps(manifest))
    kwargs = {}
    if split == "test":
        frozen, unlock = _build_lock(tmp_path, config, checkpoint)
        kwargs = {"frozen_config_path": frozen, "unlock_path": unlock}
    metrics = evaluate.evaluate_checkpoint(config, checkpoint, split, device="cpu", num_workers=0,
                                           student_factory=StubStudent, **kwargs)
    directory = Path(config["output_dir"]) / config["run_name"]
    assert json.loads((directory / f"{split}_metrics_selected.json").read_text()) == metrics
    rows = [r for r in manifest["records"] if r["split"] == split]
    for row in rows:
        with views.load_oriented_rgb(Path(config["image_root"]) / row["path"]) as image:
            reads.append(views.student_views(image))
    with torch.no_grad():
        outputs = [model(batch) for batch in torch.stack(reads).split(config["batch_size"])]
        over = torch.cat([out["s_over"] for out in outputs])
        pooled = torch.cat([out["pooled"] for out in outputs])
        expected_probs = (over.softmax(-1) + pooled.softmax(-1)) / 2
    with np.load(directory / f"{split}_predictions_selected.npz", allow_pickle=False) as saved:
        assert set(saved.files) == {"image_ids", "labels", "s_over", "pooled", "fused_probs"}
        np.testing.assert_array_equal(saved["image_ids"], [r["image_id"] for r in rows])
        labels = saved["labels"]
        np.testing.assert_array_equal(labels, [r["label"] for r in rows])
        np.testing.assert_array_equal(saved["s_over"], over.numpy())
        np.testing.assert_array_equal(saved["pooled"], pooled.numpy())
        np.testing.assert_array_equal(saved["fused_probs"], expected_probs.numpy())
        correct = saved["fused_probs"].argmax(axis=1) == labels
        assert metrics["accuracy"] == correct.mean()
        assert metrics["macro_recall"] == np.mean([correct[labels == c].mean() for c in np.unique(labels)])
        true_probs = saved["fused_probs"][np.arange(len(rows)), labels].astype(np.float64)
        assert metrics["nll"] == -np.log(true_probs).mean()


def test_zero_fused_true_class_probability_uses_log_space_nll():
    model = StubStudent(3, "mobilenet_v3_small")
    with torch.no_grad():
        for p in model.parameters():
            p.zero_()
        model.overview_head.bias.copy_(torch.tensor([1000., -1000., 400.]))
        model.detail_values.bias.copy_(torch.tensor([-900., -1000., 1000.]))
    batch = {"views": torch.zeros(1, 10, 3, 1, 1).expand(1, 10, 3, 224, 224),
             "y": torch.tensor([1]), "image_ids": ["underflow"]}
    out = model(batch["views"])
    assert (out["s_over"].softmax(-1) + out["pooled"].softmax(-1))[0, 1] == 0
    pred, metrics = evaluate.evaluate_model(model, [batch], "cpu")
    assert pred["fused_probs"][0, 1] == 0
    assert np.isfinite(metrics["nll"])
    a, b = (out[k][0].detach().double().numpy() for k in ("s_over", "pooled"))
    log_a, log_b = (x[1] - np.logaddexp.reduce(x) for x in (a, b))
    assert metrics["nll"] == np.log(2.) - np.logaddexp(log_a, log_b)


class PairedLogits(torch.nn.Module):
    def forward(self, views):
        return {"s_over": views[:, 0], "pooled": views[:, 1]}


def test_positive_true_probabilities_are_bitwise_unchanged():
    views = torch.tensor([[[0., -100.], [0., -98.]], [[0., 2.], [0., -3.]], [[1., 2.], [4., 3.]]])
    batch = {"views": views, "y": torch.tensor([1, 0, 1]), "image_ids": ["a", "b", "c"]}
    old = ((views[:, 0].softmax(-1) + views[:, 1].softmax(-1)) / 2).numpy()
    truth = batch["y"].numpy()
    true_probs = old[np.arange(3), truth].astype(np.float64)
    assert (true_probs > 0).all()
    pred, metrics = evaluate.evaluate_model(PairedLogits(), [batch], "cpu")
    for key, expected in (("s_over", views[:, 0].numpy()), ("pooled", views[:, 1].numpy()),
                          ("fused_probs", old), ("labels", truth), ("image_ids", np.asarray(batch["image_ids"]))):
        assert pred[key].dtype == expected.dtype and pred[key].tobytes() == expected.tobytes()
    assert metrics["nll"].hex() == float(-np.log(true_probs).mean()).hex()
    assert metrics["accuracy"] == 1 / 3 and metrics["macro_recall"] == 0.5


def test_log_space_only_for_zero_rows():
    views = torch.tensor([[[0., -110.], [0., -120.]], [[0., -90.], [0., -93.]]])
    batch = {"views": views, "y": torch.tensor([1, 1]), "image_ids": ["a", "b"]}
    pred, metrics = evaluate.evaluate_model(PairedLogits(), [batch], "cpu")
    a, b = pred["fused_probs"][:, 1]
    assert a == 0 and b > 0
    expected = (np.log(2.) - np.logaddexp(-110., -120.) - np.log(float(b))) / 2
    assert metrics["nll"].hex() == float(expected).hex()


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -float("inf")])
@pytest.mark.parametrize("head", [0, 1])
def test_nonfinite_logits_are_rejected(bad, head):
    views = torch.zeros(1, 2, 3)
    views[0, head, 2] = bad
    with pytest.raises(FloatingPointError, match="logits"):
        evaluate.evaluate_model(PairedLogits(), [{"views": views, "y": torch.tensor([0]),
                                                  "image_ids": ["bad"]}], "cpu")


def _cli_with_stub(monkeypatch):
    real = evaluate.evaluate_checkpoint

    def stubbed(*args, **kwargs):
        return real(*args, student_factory=StubStudent, **kwargs)

    monkeypatch.setattr(evaluate, "evaluate_checkpoint", stubbed)


def test_cli_evaluates_validation_and_prints_the_written_metrics(tmp_path, monkeypatch, capsys):
    config = make_job(tmp_path, n_val=4, n_test=2)
    config_path = tmp_path / "job.json"
    config_path.write_text(json.dumps(config))
    checkpoint = tmp_path / "selected.pt"
    _checkpoint(config, checkpoint)
    _cli_with_stub(monkeypatch)
    evaluate.main(["--config", str(config_path), "--checkpoint", str(checkpoint), "--split", "val",
                   "--device", "cpu", "--num-workers", "0"])
    printed = json.loads(capsys.readouterr().out)
    directory = Path(config["output_dir"]) / config["run_name"]
    assert json.loads((directory / "val_metrics_selected.json").read_text()) == printed


def test_cli_refuses_test_without_unlock_and_writes_nothing(tmp_path, monkeypatch, capsys):
    config = make_job(tmp_path, n_val=4, n_test=2)
    config_path = tmp_path / "job.json"
    config_path.write_text(json.dumps(config))
    checkpoint = tmp_path / "selected.pt"
    _checkpoint(config, checkpoint)
    _cli_with_stub(monkeypatch)
    with pytest.raises(SystemExit) as exit_info:
        evaluate.main(["--config", str(config_path), "--checkpoint", str(checkpoint), "--split", "test",
                       "--device", "cpu", "--num-workers", "0"])
    assert exit_info.value.code == 1
    assert "test evaluation requires a frozen config and an unlock file" in capsys.readouterr().err
    directory = Path(config["output_dir"]) / config["run_name"]
    assert not list(directory.glob("test_*")) if directory.exists() else True


# v3: the validation stop rule gates test evaluation -------------------------------------------------------


def _v3_case(tmp_path):
    from tests.analysis.fixtures import Case

    # The full matrix trains every H2 control method that the preregistration requires.
    case = Case(tmp_path, full=True)
    case.authorize()
    name = next(n for n, c in case.configs.items() if c["dataset"] == "cub" and c["method"] == case.main)
    return case, name


def _evaluate_v3(case, name, **locations):
    from tests.analysis.fixtures import TinyStudent

    return evaluate.evaluate_checkpoint(case.configs[name], case.directory(name) / "selected.pt", "test",
                                        case.frozen, case.token, device="cpu", num_workers=0,
                                        student_factory=TinyStudent, **locations)


def _locations(case):
    return {"work": case.root, "preregistration": case.registration}


def test_v3_test_evaluation_is_refused_when_the_stop_rule_triggers(tmp_path):
    case, name = _v3_case(tmp_path)
    for run in case.configs.values():
        if run["dataset"] == "cub":
            case.prediction(run, True)
    with pytest.raises(PermissionError, match="test remains sealed"):
        _evaluate_v3(case, name, **_locations(case))
    assert not list(tmp_path.rglob("test_*"))


def test_v3_test_evaluation_is_refused_without_validation_predictions(tmp_path):
    case, name = _v3_case(tmp_path)
    (case.directory(name) / "val_predictions_selected.npz").unlink()
    with pytest.raises(PermissionError, match="validation"):
        _evaluate_v3(case, name, **_locations(case))
    assert not list(tmp_path.rglob("test_*"))


def test_v3_test_evaluation_requires_the_matrix_for_the_stop_rule(tmp_path):
    case, name = _v3_case(tmp_path)
    with pytest.raises(PermissionError, match="--work and --preregistration"):
        _evaluate_v3(case, name)
    assert not list(tmp_path.rglob("test_*"))


def test_v3_stop_rule_that_proceeds_hands_over_to_the_frozen_inputs(tmp_path):
    """With the stop rule cleared, the remaining lock checks decide (here the sealed development manifest)."""
    case, name = _v3_case(tmp_path)
    with pytest.raises(PermissionError, match="manifest SHA256 does not match the frozen dataset"):
        _evaluate_v3(case, name, **_locations(case))
    assert not list(tmp_path.rglob("test_*"))
