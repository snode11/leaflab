from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import torch

from experiments.ravd import configs, cub_dev, jobs, losses, objectives, selection, train
from experiments.ravd.data.dataset import RAVDDataset, make_loader
from tests.ravd._support import make_job
from tests.ravd.test_configs import make_paths
from tests.ravd.test_selection import change_config, make_spec
from tests.ravd.test_train import StubStudent


SEEDS = (17, 29, 43)
GRID = [("dravd_js1_b1", "js_match_g1.npz", 1), ("dravd_js0.5_b1", "js_match_g0.5.npz", 1),
        ("dravd_js1_b2", "js_match_g1.npz", 2), ("dravd_js0.5_b2", "js_match_g0.5.npz", 2)]
QUEUE_ARGS = ["--gpus", "0", "1", "--per-gpu", "2", "--gpu-hour-budget", "7.5", "--num-workers", "0"]


def _logits():
    gen = torch.Generator().manual_seed(29)
    shapes = ((3, 10, 5), (3, 5), (3, 9, 5))
    return tuple(torch.randn(shape, dtype=torch.float64, generator=gen, requires_grad=True) for shape in shapes)


@pytest.mark.parametrize("uniform,T", [(False, 4.0), (True, 4.0), (False, 1.75)])
def test_chain_rule_matches_view_kd_and_student_gradients(uniform, T):
    teacher, over, detail = _logits()
    y = torch.tensor([3, 0, 4])
    weights = torch.linspace(0, 2, 27, dtype=torch.float64).reshape(3, 9)
    tc = (torch.ones_like(weights) if uniform else weights).requires_grad_()
    nc = tc.detach().clone().requires_grad_()
    actual = losses.decoupled_view_kd(teacher, over, detail, y, tc, nc, 1, T=T)
    expected = losses.view_kd(teacher, over, detail, T=T, local_weights=None if uniform else tc)
    torch.testing.assert_close(actual, expected, atol=1e-10, rtol=0)
    grad_over, grad_detail, *fixed = torch.autograd.grad(actual, (over, detail, teacher, tc, nc), allow_unused=True)
    assert fixed == [None, None, None]
    for got, want in zip((grad_over, grad_detail), torch.autograd.grad(expected, (over, detail))):
        torch.testing.assert_close(got, want, atol=1e-10, rtol=0)


def test_objective_with_independent_tables_matches_probability_definition():
    teacher, over, detail = _logits()
    y = torch.tensor([4, 1, 0])
    w_tc = torch.linspace(0, 2, 27, dtype=torch.float64).reshape(3, 9)
    w_nc = w_tc.flip((0, 1))
    T = losses.TEMPERATURE
    q = (teacher.detach() / T).softmax(-1)
    p = (detail / T).softmax(-1)
    keep = torch.arange(5) != y[:, None, None]
    q_other = q[:, 1:].masked_select(keep).reshape(3, 9, 4)
    p_other = p.masked_select(keep).reshape(3, 9, 4)
    q_mass, p_mass = q_other.sum(-1, keepdim=True), p_other.sum(-1, keepdim=True)

    def kl(a, b):
        return (a * (a.log() - b.log())).sum(-1)

    tc = kl(torch.cat((1 - q_mass, q_mass), -1), torch.cat((1 - p_mass, p_mass), -1))
    nc = kl(q_other / q_mass, p_other / p_mass)
    local = w_tc * tc + 2 * w_nc * q_mass.squeeze(-1) * nc
    view = T**2 / 10 * (kl(q[:, 0], (over / T).softmax(-1)) + local.sum(1)).mean()
    pooled, glob = detail.mean(1), teacher[:, 0].detach()
    batch = {"t_views": teacher, "t_glob": glob, "y": y, "weights": w_tc, "weights_nc": w_nc}
    objective = objectives.build_objective("dravd", {"beta_nc": 2}, coef_a=0.5, coef_b=3)
    total, terms = objective({"s_over": over, "s_det": detail, "pooled": pooled}, batch, epoch=1)
    assert terms.keys() == {"H", "K", "V"}
    assert terms["V"] == pytest.approx(view.item(), abs=1e-10, rel=0)
    torch.testing.assert_close(total, losses.base_objective(glob, over, pooled, y) + 0.5 * view,
                               atol=1e-10, rtol=0)


@pytest.mark.parametrize("tc_weight", [0.0, 1.0])
def test_saturated_float32_true_class_keeps_finite_loss_and_gradients(tc_weight):
    teacher = torch.tensor([0., 4., -2., 1.], dtype=torch.float32).repeat(2, 10, 1)
    y = torch.tensor([1, 3])
    teacher[0, :, 1] = 96
    teacher[1, :, 3] = 10000
    actual_true = (teacher / losses.TEMPERATURE).softmax(-1)[torch.arange(2), :, y]
    assert torch.equal(actual_true, torch.ones_like(actual_true))
    over = torch.zeros(2, 4, requires_grad=True)
    detail = torch.zeros(2, 9, 4)
    detail[0, :, 1], detail[1, :, 3] = 10000, -10000
    detail.requires_grad_()
    loss = losses.decoupled_view_kd(teacher, over, detail, y, torch.full((2, 9), tc_weight),
                                    torch.ones(2, 9), 2)
    grad_over, grad_detail = torch.autograd.grad(loss, (over, detail))
    assert all(torch.isfinite(t).all() for t in (loss, grad_over, grad_detail))
    if tc_weight == 0:
        # The first row retains representable non-target mass after q_y itself rounds to one.
        assert grad_detail[0].abs().sum() > 0
        assert torch.count_nonzero(grad_detail[0, :, y[0]]) == 0


def test_table_and_view_target_config_contracts(tmp_path):
    base = configs.base_config(configs.load_paths(make_paths(tmp_path)), "cub", "mobilenet_v3_small", 17,
                               "example", tmp_path / "runs")
    d = configs.method_config(base, "dravd", {"beta_nc": 1.5}, 0.5, "tc.npz", weight_table_nc=Path("nc.npz"))
    directory = Path(base["weights_dir"])
    assert d["weight_table_path"] == str(directory / "tc.npz")
    assert d["weight_table_nc_path"] == str(directory / "nc.npz")
    assert train.validate_config(d) == d
    with pytest.raises(ValueError, match="weight_table_nc_path"):
        train.validate_config({k: v for k, v in d.items() if k != "weight_table_nc_path"})
    with pytest.raises(ValueError, match="weight_table_path"):
        train.validate_config({**d, "weight_table_path": None})
    for bad in (None, "", "  ", "bad\0name", 9):
        with pytest.raises(ValueError, match="weight_table_nc_path"):
            train.validate_config({**d, "weight_table_nc_path": bad})
    for filename in ("", ".", "..", "../w.npz", "nested/w.npz", "/w.npz", "w\0.npz"):
        with pytest.raises(ValueError, match="weight_table_nc"):
            configs.method_config(base, "dravd", {"beta_nc": 2}, 1, "tc.npz", weight_table_nc=filename)
    for beta in (0, -1, True, "2", float("inf"), float("nan")):
        with pytest.raises(ValueError, match="beta_nc"):
            train.validate_config({**d, "method_params": {"beta_nc": beta}})
    for params in ({}, {"beta_nc": 2, "extra": 1}):
        with pytest.raises(ValueError, match="method_params"):
            train.validate_config({**d, "method_params": params})

    for method in ("A", "B", "C_w", "weighted"):
        table = "w.npz" if method in ("C_w", "weighted") else None
        cfg = configs.method_config(base, method, {}, 0.5, table)
        assert "weight_table_nc_path" not in cfg
        for forbidden in (None, "nc.npz"):
            with pytest.raises(ValueError, match="weight_table_nc_path"):
                train.validate_config({**cfg, "weight_table_nc_path": forbidden})
        oof = {**cfg, "view_target_logits_path": "oof_view_logits.npz"}
        if method in ("B", "weighted"):
            assert train.validate_config(oof) == oof
        else:
            with pytest.raises(ValueError, match="view_target_logits_path"):
                train.validate_config(oof)
    with pytest.raises(ValueError, match="view_target_logits_path"):
        train.validate_config({**d, "view_target_logits_path": "oof_view_logits.npz"})


def test_training_reads_both_tables_and_weighted_oof_targets(tmp_path):
    base = make_job(tmp_path, n_train=4, n_val=2, n_test=0)
    formal = RAVDDataset(base, "train")
    ids = formal.image_ids
    tc = np.arange(len(ids) * 9, dtype=np.float64).reshape(-1, 9) / 17
    nc = tc[::-1].copy() + 0.25
    tc_path, nc_path = tmp_path / "tc.npz", tmp_path / "nc.npz"
    for path, values in ((tc_path, tc), (nc_path, nc)):
        np.savez(path, image_ids=ids, weights=values)
    d = {**base, "method": "dravd", "method_params": {"beta_nc": 2}, "weight_table_path": str(tc_path),
         "weight_table_nc_path": str(nc_path), "run_name": "dravd", "epochs": 1}
    data = RAVDDataset(d, "train")
    order = np.array([2, 0])
    batch = next(iter(make_loader(data, 2, order=order, num_workers=0)))
    assert batch["image_ids"] == [ids[i] for i in order]
    for key, values in (("weights", tc), ("weights_nc", nc)):
        np.testing.assert_array_equal(batch[key].numpy(), values[order].astype(np.float32))
    assert torch.equal(data.t_views, formal.t_views)
    assert "weights_nc" not in RAVDDataset({**d, "weight_table_nc_path": "absent"}, "val")[0]

    logits = -formal.t_views.numpy()
    oof_path = tmp_path / "oof_view_logits.npz"
    np.savez(oof_path, image_ids=ids, logits=logits)
    oof = {**base, "method": "weighted", "weight_table_path": str(tc_path), "view_target_logits_path": str(oof_path),
           "run_name": "B_oof_w", "epochs": 1}
    data = RAVDDataset(oof, "train")
    assert torch.equal(data.t_glob, formal.t_glob)
    np.testing.assert_array_equal(data.t_views.numpy(), logits)
    np.testing.assert_array_equal(data.weights.numpy(), tc.astype(np.float32))
    for cfg, field in ((d, "weight_table_nc_path"), (oof, "view_target_logits_path")):
        record = train.run_training(cfg, device="cpu", num_workers=0, student_factory=StubStudent)
        assert record["status"] == "completed"
        assert record["input_sha256"][field] == train.file_sha256(cfg[field])
        history = json.loads((Path(cfg["output_dir"]) / cfg["run_name"] / "history.json").read_bytes())
        assert history[0]["loss_components"].keys() == {"total", "H", "K", "V"}
    for bad_ids, values, error in ((ids[::-1], nc, "image_ids"), ([*ids[:-1], "other"], nc, "image_ids"),
                                   (ids, nc[:-1], "shape"), (ids, nc[:, :-1], "shape")):
        np.savez(nc_path, image_ids=bad_ids, weights=values)
        with pytest.raises(ValueError, match=error):
            RAVDDataset(d, "train")


def _queue_configs(out, action):
    queue = jobs.load_queue(out / f"cub_{action}.json")
    assert (queue.gpus, queue.per_gpu, queue.gpu_hour_budget, queue.num_workers) == ([0, 1], 2, 7.5, 0)
    return [json.loads(Path(job["config_path"]).read_bytes()) for job in queue.jobs]


def test_amend_step2_order_settings_and_selection_spec(tmp_path):
    paths = make_paths(tmp_path)
    entry = configs.load_paths(paths)["datasets"]["cub"]
    choice = tmp_path / "B_a.json"
    choice.write_text(json.dumps({"stage": "B_a", "chosen": "B_a0.5", "chosen_config": {"method": "B", "coef_a": 0.5}}))
    out = tmp_path / "queues"
    assert cub_dev.main(["amend_step2", "--paths", str(paths), "--out", str(out), "--selection", str(choice),
                         *QUEUE_ARGS]) == 0
    generated = _queue_configs(out, "amend_step2")
    expected = {label: {str(s): f"cub_mnv3s_{label}_s{s}" for s in SEEDS} for label, _, _ in GRID}
    assert len(generated) == 12
    grid_by_seed = [(label, nc, beta, seed) for label, nc, beta in GRID for seed in SEEDS]
    for cfg, (label, nc, beta, seed) in zip(generated, grid_by_seed, strict=True):
        assert (cfg["run_name"], cfg["seed"], cfg["method"], cfg["method_params"], cfg["coef_a"]) == (
            expected[label][str(seed)], seed, "dravd", {"beta_nc": beta}, 0.5)
        assert Path(cfg["weight_table_path"]) == Path(entry["weights_dir"]) / "bw_tc_g1.npz"
        assert Path(cfg["weight_table_nc_path"]) == Path(entry["weights_dir"]) / nc
        assert "view_target_logits_path" not in cfg
    spec = json.loads((out / "select_D_ravd.json").read_bytes())
    selection._validate_spec(spec)
    assert spec == {"stage": "D_ravd", "schema": "ravd_selection_v1", "seeds": list(SEEDS),
                    "order": list(expected), "candidates": expected, "manifest_path": entry["manifest_path"],
                    "output_dir": str(out / "runs")}


@pytest.mark.parametrize("beta,bw_label,d_label,nc", [
    (1, "js_match_g1", "dravd_js0.5_b1", "js_match_g0.5.npz"),
    (2, "bw_tc_g0.5", "dravd_js1_b2", "js_match_g1.npz"),
])
def test_amend_step3_reuses_selected_runs_and_only_queues_controls(tmp_path, beta, bw_label, d_label, nc):
    source = tmp_path / "selection"
    spec = json.loads(make_spec(source, {bw_label: "1111", d_label: "1111"}).read_bytes())
    paths_file = make_paths(tmp_path)
    paths = configs.load_paths(paths_file)
    paths["datasets"]["cub"]["manifest_path"] = str(source / "manifest.json")
    paths_file.write_text(json.dumps(paths))
    runs = source / "runs"
    chosen = {}
    for stage, label, method, params, table, table_nc in (
        ("B_w", bw_label, "weighted", {}, f"{bw_label}.npz", None),
        ("D_ravd", d_label, "dravd", {"beta_nc": beta}, "bw_tc_g1.npz", nc),
    ):
        by_seed = spec["candidates"][label]
        for seed in SEEDS:
            base = configs.base_config(paths, "cub", "mobilenet_v3_small", seed, label, runs, epochs=3)
            cfg = configs.method_config(base, method, params, 0.5, table, table_nc)
            cfg["run_name"] = by_seed[str(seed)]
            change_config(runs / cfg["run_name"], **cfg)
        stage_spec = source / f"select_{stage}.json"
        stage_spec.write_text(json.dumps({**spec, "stage": stage, "order": [label], "candidates": {label: by_seed}}))
        chosen[stage] = selection.select(stage_spec)["chosen_config"]

    paths["datasets"]["cub"]["weights_dir"] = str(tmp_path / "other-tables")
    paths_file.write_text(json.dumps(paths))
    out = tmp_path / "controls"
    assert cub_dev.main(["amend_step3", "--paths", str(paths_file), "--out", str(out), "--output-dir", str(runs),
                         "--bw-selection", str(runs / "_selection/B_w.json"),
                         "--dravd-selection", str(runs / "_selection/D_ravd.json"), *QUEUE_ARGS]) == 0
    generated = _queue_configs(out, "amend_step3")
    expected_controls = ["B_oof_w", "dravd_same"] if beta == 2 else ["B_oof_w"]
    assert len(generated) == (6 if beta == 2 else 3)
    for cfg, (label, seed) in zip(generated, [(label, seed) for label in expected_controls for seed in SEEDS],
                                  strict=True):
        if label == "B_oof_w":
            original = chosen["B_w"]
            changes = {"view_target_logits_path": str(Path(original["formal_head_path"]).parent / "oof_view_logits.npz")}
        else:
            original = chosen["D_ravd"]
            changes = {"weight_table_nc_path": original["weight_table_path"]}
        assert cfg == {**original, **changes, "seed": seed, "run_name": f"cub_mnv3s_{label}_s{seed}",
                       "output_dir": str(runs)}
    final = out / "select_final.json"
    final_spec = json.loads(final.read_bytes())
    selection._validate_spec(final_spec)
    assert final_spec == {**spec, "stage": "final", "order": [bw_label, d_label], "output_dir": str(runs),
                          "manifest_path": str(source / "manifest.json")}
    assert selection.select(final)["chosen"] == bw_label
