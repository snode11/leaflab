"""Step-3 mechanism controls: cross-image donor labels, fixed edge-label mismatch, same-strip ranking
and the edge-readout comparison of the replay plus direct region ranking main method."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import torch
from torch import nn
import torch.nn.functional as F

from experiments.ravd import perms, single_step3 as step3, single_targets, single_training as training, students, train, views
from experiments.ravd.data.dataset import make_loader
from experiments.ravd.objectives import build_objective
from experiments.ravd.single_comparisons import EDGE_PAIRS, edge_geometry
from experiments.ravd.single_ranking import REPLAY_RANK, STRIP_RANK, ranking_loss
from tests.ravd.test_single_ranking import SpatialStudent, _batch
from tests.ravd.test_single_step3 import _full_batch, _inputs, _main_config, _run


RANKING_MAINS = ("region_rank", "edge_rank", *REPLAY_RANK)
NEW_CONTROLS = (step3.DONOR_CONTROL, step3.RANK_VFIXED, step3.STRIP_CONTROL)


@pytest.fixture(scope="module")
def mech(tmp_path_factory):
    root = tmp_path_factory.mktemp("mechanism")
    patch = pytest.MonkeyPatch()
    patch.setattr(students, "build_student", SpatialStudent)
    g, raw = _inputs(root)
    manifest = Path(g["manifest_path"])
    single_targets.edge_targets(manifest, root, root / "edges_oof.npz")
    single_targets.donor_targets(manifest, root, root / "edges_donor.npz")
    targets = {"crop_replay": str(root / "crop.npz"), "region_rank": str(root / "edges_oof.npz"),
               "edge_rank": str(root / "edges_oof.npz"), STRIP_RANK: str(root / "edges_oof.npz")}
    reports = {}
    for method, path in targets.items():
        training.calibrate(g, method, path, root / f"{method}.json", "cpu", 0)
        reports[method] = json.loads((root / f"{method}.json").read_bytes())
    yield SimpleNamespace(root=root, g=g, raw=raw, targets=targets, reports=reports)
    patch.undo()


def _control(p, control, main, rank_multiplier=1.0):
    cfg = _main_config(p, main)
    if main in REPLAY_RANK:
        rank = REPLAY_RANK[main]
        cfg["method_params"]["rank_scale_multiplier"] = rank_multiplier
        cfg["coef_b"] = p.reports[rank]["ratio"] * rank_multiplier
    cfg.update(run_name=f"{control}_{main}", method=control, method_params={"main": main, **cfg["method_params"]})
    if control == step3.DONOR_CONTROL:
        cfg["control_targets_path"] = str(p.root / "edges_donor.npz")
    if control == step3.STRIP_CONTROL:
        if main in REPLAY_RANK:
            cfg.update(rank_gradient_scale_path=str(p.root / f"{STRIP_RANK}.json"),
                       coef_b=p.reports[STRIP_RANK]["ratio"] * rank_multiplier)
        else:
            cfg.update(gradient_scale_path=str(p.root / f"{STRIP_RANK}.json"),
                       coef_a=p.reports[STRIP_RANK]["ratio"] * cfg["method_params"]["scale_multiplier"])
    return cfg


# ----------------------------------------------------------------------- same-strip ranking


def _explicit_strip_loss(head, features, sizes, batch, mask):
    reference = []
    for i, (width, height) in enumerate(sizes):
        h, w = features.shape[-2:]
        fine = features[i].repeat_interleave(height, -2).repeat_interleave(width, -1)
        masks = torch.zeros((9, height * h, width * w), dtype=torch.bool)
        for r, (left, top, right, bottom) in enumerate(views.grid_boxes(width, height)[1:]):
            masks[r, top * h:bottom * h, left * w:right * w] = True
        y, c = int(batch["y"][i]), int(batch["confusers"][i])
        terms = []
        for e, (j, k) in enumerate(EDGE_PAIRS):
            if not mask[i, e]:
                continue
            a, b = masks[j] & ~masks[k], masks[k] & ~masks[j]
            logits = [head(fine[:, strip].mean(-1)) for strip in (a, b)]
            score = (logits[0][y] - logits[0][c]) - (logits[1][y] - logits[1][c])
            terms.append(F.binary_cross_entropy_with_logits(score, batch["edge_targets"][i, e]))
        reference.append(torch.stack(terms).mean() if terms else features[i].sum() * 0)
    return torch.stack(reference).mean()


def test_strip_rank_matches_explicit_strip_pooling_and_edge_mask():
    sizes = [(11, 7), (2, 8), (1, 1)]
    batch = _batch(sizes)
    torch.manual_seed(3)
    features = batch["views"][:, 0, :, :3].clone().requires_grad_()
    head = nn.Sequential(nn.Linear(3, 5), nn.SiLU(), nn.Linear(5, 3)).double()
    overview = head(features.mean((-2, -1)))
    actual = ranking_loss(STRIP_RANK, head, features, overview, batch)
    expected = _explicit_strip_loss(head, features, sizes, batch, batch["valid_edges"])
    assert batch["valid_edges"].sum(1).tolist() == [12, 6, 0]
    torch.testing.assert_close(actual, expected, rtol=1e-12, atol=1e-13)
    torch.testing.assert_close(torch.autograd.grad(actual, features)[0], torch.autograd.grad(expected, features)[0],
                               rtol=1e-10, atol=1e-13)

    mask = batch["valid_edges"].clone()
    mask[0, [0, 7, 11]] = False
    masked = ranking_loss(STRIP_RANK, head, features, overview, {**batch, "edge_mask": mask})
    torch.testing.assert_close(masked, _explicit_strip_loss(head, features, sizes, batch, mask), rtol=1e-12, atol=1e-13)
    for method in ("region_rank", "edge_rank"):
        none = ranking_loss(method, head, features, overview, {**batch, "edge_mask": torch.zeros_like(mask)})
        assert none.item() == 0
    with pytest.raises(ValueError, match="edge_mask"):
        ranking_loss(STRIP_RANK, head, features, overview, {**batch, "edge_mask": torch.ones_like(mask)})


def test_strip_rank_calibration_and_control_coefficients(mech):
    report = mech.reports[STRIP_RANK]
    baseline = mech.reports["crop_replay"]
    assert report["method"] == STRIP_RANK and report["ratio"] > 0
    assert (report["image_ids"], report["initial_state_sha256"]) == (baseline["image_ids"], baseline["initial_state_sha256"])
    with pytest.raises(ValueError, match="reuses"):
        training.calibrate(mech.g, step3.STRIP_CONTROL, mech.targets[STRIP_RANK], mech.root / "x.json", "cpu", 0)

    cfg = _control(mech, step3.STRIP_CONTROL, "replay_region_rank", 0.25)
    assert train.validate_config(cfg)
    training.check_calibrations(cfg)
    assert cfg["coef_a"] == baseline["ratio"] * 0.25 and cfg["coef_b"] == report["ratio"] * 0.25
    for key in ("coef_a", "coef_b"):
        with pytest.raises(ValueError, match="calibration"):
            training.training_objective({**cfg, key: np.nextafter(cfg[key], np.inf)})
    region = str(mech.root / "region_rank.json")
    with pytest.raises(ValueError, match="calibration"):
        training.check_calibrations({**cfg, "rank_gradient_scale_path": region,
                                     "coef_b": mech.reports["region_rank"]["ratio"] * 0.25})
    with pytest.raises(ValueError, match="calibration"):
        training.check_calibrations({**cfg, "method": "replay_region_rank",
                                     "method_params": {k: v for k, v in cfg["method_params"].items() if k != "main"}})

    single = _control(mech, step3.STRIP_CONTROL, "edge_rank")
    training.check_calibrations(single)
    assert single["coef_a"] == report["ratio"] * 0.25
    with pytest.raises(ValueError, match="calibration"):
        training.check_calibrations({**single, "gradient_scale_path": str(mech.root / "edge_rank.json")})
    with pytest.raises(ValueError, match="ranking main"):
        train.validate_config({**single, "method_params": {**single["method_params"], "main": "region_uniform"}})


# -------------------------------------------------------------------- cross-image donor


def test_select_donors_same_class_other_fold_deterministic_and_order_free():
    ids = [f"im{i:02d}" for i in range(40)]
    labels = np.arange(40) % 4
    folds = (np.arange(40) // 4) % 5
    donors = single_targets.select_donors(ids, labels, folds)
    assert (donors != np.arange(40)).all()
    assert (labels[donors] == labels).all() and (folds[donors] != folds).all()
    np.testing.assert_array_equal(single_targets.select_donors(ids, labels, folds), donors)
    order = np.random.default_rng(5).permutation(40)
    shuffled = single_targets.select_donors([ids[i] for i in order], labels[order], folds[order])
    assert [ids[order[d]] for d in shuffled] == [ids[donors[i]] for i in order]
    for i in range(40):
        candidates = [c for c in range(40) if labels[c] == labels[i] and folds[c] != folds[i]]
        keys = {c: single_targets.hashlib.sha256(f"{single_targets.SALT_DONOR}|{ids[i]}|{ids[c]}".encode()).hexdigest()
                for c in candidates}
        assert donors[i] == min(candidates, key=lambda c: (keys[c], ids[c]))
    with pytest.raises(ValueError, match="another fold"):
        single_targets.select_donors(["a", "b"], [0, 0], [1, 1])


def test_donor_table_recomputes_b_with_receiver_label_and_confuser(mech, tmp_path, monkeypatch):
    main = dict(np.load(mech.root / "edges_oof.npz"))
    table = dict(np.load(mech.root / "edges_donor.npz"))
    meta = json.loads(str(table["metadata"]))
    assert meta["label_source"] == "cross_image_donor" and "confuser_source" not in meta and meta["kind"] == "edges"
    ids, labels = table["image_ids"].tolist(), table["labels"]
    rows = {r["image_id"]: r for r in json.loads(Path(mech.g["manifest_path"]).read_bytes())["records"]}
    donor_rows = [ids.index(d) for d in table["donor_ids"]]
    for i, d in enumerate(donor_rows):
        assert d != i and labels[d] == labels[i] and rows[ids[d]]["fold"] != rows[ids[i]]["fold"]
    np.testing.assert_array_equal(table["confusers"], main["confusers"])
    np.testing.assert_array_equal(table["oriented_sizes_wh"], main["oriented_sizes_wh"])
    for i, d in enumerate(donor_rows):
        y, c = labels[i], table["confusers"][i]
        m = mech.raw[d, 1:, y].astype(np.float64) - mech.raw[d, 1:, c]
        np.testing.assert_array_equal(table["edge_targets"][i], [0.5 * (1 + np.sign(m[j] - m[k])) for j, k in EDGE_PAIRS])
        np.testing.assert_array_equal(table["valid_edges"][i], main["valid_edges"][i] & main["valid_edges"][d])
    assert not main["valid_edges"][0].any() and not table["valid_edges"][0].any()

    # A donor without valid edges removes every edge of its receiver.
    forced = np.asarray(donor_rows)
    receiver = next(i for i in range(len(ids)) if labels[i] == labels[0] and rows[ids[i]]["fold"] != rows[ids[0]]["fold"])
    forced[receiver] = 0
    monkeypatch.setattr(single_targets, "select_donors", lambda *args: forced)
    single_targets.donor_targets(Path(mech.g["manifest_path"]), mech.root, tmp_path / "forced.npz")
    with np.load(tmp_path / "forced.npz") as other:
        assert main["valid_edges"][receiver].all() and not other["valid_edges"][receiver].any()
    monkeypatch.undo()

    monkeypatch.setattr(sys, "argv", ["single_targets", "donor", "--manifest", mech.g["manifest_path"],
                                      "--teacher-dir", str(mech.root), "--out", str(tmp_path / "again.npz")])
    single_targets.main()
    again = dict(np.load(tmp_path / "again.npz"))
    for key in ("donor_ids", "edge_targets", "valid_edges", "confusers"):
        np.testing.assert_array_equal(again[key], table[key])


def test_donor_control_loads_masks_and_rejects_mismatched_tables(mech, tmp_path):
    cfg = _control(mech, step3.DONOR_CONTROL, "replay_region_rank", 0.25)
    data = training.SingleImageTrainingData(cfg)
    main = training.SingleImageTrainingData(_main_config(mech, "replay_region_rank"))
    with np.load(cfg["control_targets_path"]) as table:
        torch.testing.assert_close(data.extra_targets["edge_targets"], torch.from_numpy(table["edge_targets"]))
        assert torch.equal(data.extra_targets["edge_mask"], torch.from_numpy(table["valid_edges"]))
    assert torch.equal(data.extra_targets["valid_edges"], main.extra_targets["valid_edges"])
    assert torch.equal(data.extra_targets["confusers"], main.extra_targets["confusers"])
    batch = next(iter(make_loader(data, 4, num_workers=0)))
    assert batch["edge_mask"].dtype == torch.bool and batch["edge_mask"].shape == (4, 12)

    with pytest.raises(ValueError, match="label source"):
        training.SingleImageTrainingData({**cfg, "control_targets_path": cfg["edge_targets_path"]})
    with pytest.raises(ValueError, match="label source"):
        training.SingleImageTrainingData({**_main_config(mech, "replay_region_rank"),
                                          "edge_targets_path": cfg["control_targets_path"]})
    for name, change in (("confusers", lambda t: 3 - t["labels"] - t["confusers"]),
                         ("donor_ids", lambda t: np.roll(t["donor_ids"], 1)),
                         ("valid_edges", lambda t: np.where(np.arange(len(t["labels"]))[:, None] == 1, False,
                                                            t["valid_edges"]))):
        path = tmp_path / f"{name}.npz"
        with np.load(cfg["control_targets_path"]) as table:
            arrays = dict(table)
        arrays[name] = change(arrays)
        np.savez(path, **arrays)
        with pytest.raises(ValueError, match="differ"):
            training.SingleImageTrainingData({**cfg, "control_targets_path": str(path)})
    with pytest.raises(ValueError, match="control_targets_path"):
        train.validate_config({k: v for k, v in cfg.items() if k != "control_targets_path"})


# ------------------------------------------------------------------ fixed edge-label mismatch


def test_edge_cycles_derange_within_groups_deterministically():
    tables = perms.edge_cycle_table([f"img{i}" for i in range(200)], perms.SALT_RANK_VFIXED)
    for mapping in tables:
        assert (mapping != np.arange(12)).all()
        assert sorted(mapping[:6]) == list(range(6)) and sorted(mapping[6:]) == list(range(6, 12))
        for group in perms.EDGE_GROUPS:
            seen, edge = set(), group[0]
            while edge not in seen:
                seen.add(edge)
                edge = int(mapping[edge])
            assert seen == set(group)
    np.testing.assert_array_equal(perms.edge_cycle_table([f"img{i}" for i in range(200)], perms.SALT_RANK_VFIXED), tables)
    assert len({m.tobytes() for m in tables}) > 100
    assert not np.array_equal(perms.edge_cycles("img0", perms.SALT_VFIXED), perms.edge_cycles("img0", perms.SALT_RANK_VFIXED))
    order = sorted(range(6), key=lambda e: (perms.sort_key(perms.SALT_RANK_VFIXED, "img0", e + 1), e))
    assert [int(tables[0][order[i]]) for i in range(6)] == order[1:] + order[:1]


def test_rank_vfixed_permutes_labels_and_masks_either_invalid_side():
    batch = _batch([(11, 7), (2, 8), (1, 1)])
    ids = ["a", "b", "c"]
    targets, mask = step3.rank_vfixed(batch["edge_targets"], batch["valid_edges"], ids)
    for i, image_id in enumerate(ids):
        m = perms.edge_cycles(image_id, perms.SALT_RANK_VFIXED)
        for e in range(12):
            assert targets[i, e] == batch["edge_targets"][i, m[e]]
            assert mask[i, e] == (batch["valid_edges"][i, e] and batch["valid_edges"][i, m[e]])
    assert mask[0].all() and not mask[2].any()
    assert torch.equal(mask[1], batch["valid_edges"][1])
    # An edge whose own side or label source is invalid leaves the loss.
    valid = torch.ones(1, 12, dtype=torch.bool)
    valid[0, 3] = False
    m = perms.edge_cycles("a", perms.SALT_RANK_VFIXED)
    _, partial = step3.rank_vfixed(batch["edge_targets"][:1], valid, ["a"])
    source = int(np.flatnonzero(m == 3)[0])
    assert partial.sum() == 10 and not partial[0, 3] and not partial[0, source]
    with pytest.raises(ValueError, match="image ID"):
        step3.rank_vfixed(batch["edge_targets"], batch["valid_edges"], ids[:2])


def test_rank_vfixed_control_loads_permuted_main_labels(mech):
    for main in ("region_rank", "replay_region_rank"):
        cfg = _control(mech, step3.RANK_VFIXED, main)
        main_data = training.SingleImageTrainingData(_main_config(mech, main))
        data = training.SingleImageTrainingData(cfg)
        expected, mask = step3.rank_vfixed(main_data.extra_targets["edge_targets"],
                                           main_data.extra_targets["valid_edges"], main_data.image_ids)
        assert torch.equal(data.extra_targets["edge_targets"], expected)
        assert torch.equal(data.extra_targets["edge_mask"], mask)
        assert torch.equal(data.extra_targets["confusers"], main_data.extra_targets["confusers"])
        with pytest.raises(ValueError, match="control_targets_path"):
            train.validate_config({**cfg, "control_targets_path": str(mech.root / "edges_donor.npz")})


# ---------------------------------------------------- objectives, coefficients and training runs


CASES = [(c, m) for c in NEW_CONTROLS for m in RANKING_MAINS]


@pytest.mark.parametrize("control,main", CASES)
def test_zero_coefficients_keep_the_single_image_path(control, main):
    model = SpatialStudent(3).double()
    batch = _full_batch([(11, 7), (7, 11)])
    batch["edge_mask"] = batch["valid_edges"].clone()
    deployed = model(batch["views"])["s_over"]
    base, _ = build_objective("A", {"kd_weight": 0.25}, 0, 0)({"s_over": deployed, "pooled": deployed}, batch, 1)
    seen = []
    with model.encoder.register_forward_pre_hook(lambda _, args: seen.append(args[0])):
        actual, parts = training._control_objective(control, main, 0.25, 0., 0.)(model, batch, 1)
    expected = [batch["views"][:, 0], *(batch["crop_views"].unbind(1) if main in REPLAY_RANK else ())]
    assert len(seen) == len(expected) and all(torch.equal(a, b) for a, b in zip(seen, expected))
    assert torch.equal(actual, base) and parts["G"] == base.item()


def test_active_strip_control_adds_strip_ranking_to_replay():
    model = SpatialStudent(3).double()
    batch = _full_batch([(11, 7), (2, 8)])
    total, parts = training._control_objective(step3.STRIP_CONTROL, "replay_region_rank", 0.25, 0.3, 0.7)(model, batch, 1)
    out, features = model.forward_with_features(batch["views"])
    strip = ranking_loss(STRIP_RANK, model.overview_head, features, out["s_over"], batch)
    _, replay = training.single_region.replay_loss(model, batch)
    glob, _ = build_objective("A", {"kd_weight": 0.25}, 0, 0)(out, batch, 1)
    torch.testing.assert_close(total, glob + 0.3 * replay + 0.7 * strip, rtol=1e-13, atol=1e-14)
    assert parts[step3.STRIP_CONTROL] == strip.item()


@pytest.mark.parametrize("control,main", [(c, m) for c in NEW_CONTROLS for m in ("region_rank", "replay_region_rank")])
def test_controls_inherit_main_replay_coefficients_and_order(mech, control, main):
    main_cfg = {**_main_config(mech, main), "run_name": f"main_{main}"}
    if main in REPLAY_RANK:
        main_cfg["method_params"]["rank_scale_multiplier"] = 0.25
        main_cfg["coef_b"] = mech.reports["region_rank"]["ratio"] * 0.25
    cfg = _control(mech, control, main, 0.25)
    assert cfg["coef_a"] == (main_cfg["coef_a"] if control != step3.STRIP_CONTROL or main in REPLAY_RANK
                             else mech.reports[STRIP_RANK]["ratio"] * 0.25)
    if control != step3.STRIP_CONTROL:
        assert cfg.get("coef_b") == main_cfg.get("coef_b")
    for key in ("coef_a", "coef_b") if main in REPLAY_RANK else ("coef_a",):
        with pytest.raises(ValueError, match="calibration"):
            training.training_objective({**cfg, key: np.nextafter(cfg[key], np.inf)})
    main_record, _ = _run(main_cfg)
    record, entry = _run(cfg)
    main_history = json.loads((Path(cfg["output_dir"]) / main_cfg["run_name"] / "history.json").read_bytes())
    assert entry["order_sha256"] == main_history[0]["order_sha256"]
    assert record["initial_state_sha256"] == main_record["initial_state_sha256"]
    parts = entry["loss_components"]
    term = control if control == step3.STRIP_CONTROL else "ranking"
    if main in REPLAY_RANK:
        expected = parts["G"] + cfg["coef_a"] * parts["replay"] + cfg["coef_b"] * parts[term]
    else:
        expected = parts["G"] + cfg["coef_a"] * parts[term]
    assert parts["total"] == pytest.approx(expected, rel=2e-7)


# ------------------------------------------------------------- edge-readout comparison


def test_replay_edge_rank_quarter_multiplier_is_the_readout_comparison(mech):
    cfg = _main_config(mech, "replay_edge_rank")
    cfg["method_params"]["rank_scale_multiplier"] = 0.25
    cfg["coef_b"] = mech.reports["edge_rank"]["ratio"] * 0.25
    assert train.validate_config(cfg)
    training.check_calibrations(cfg)
    assert cfg["coef_a"] == mech.reports["crop_replay"]["ratio"] * 0.25
    assert cfg["method_params"]["scale_multiplier"] == 0.25
    with pytest.raises(ValueError, match="calibration"):
        training.check_calibrations({**cfg, "coef_b": mech.reports["edge_rank"]["ratio"]})
    with pytest.raises(ValueError, match="calibration"):
        training.check_calibrations({**cfg, "rank_gradient_scale_path": str(mech.root / "region_rank.json"),
                                     "coef_b": mech.reports["region_rank"]["ratio"] * 0.25})
