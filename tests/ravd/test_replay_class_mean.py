"""Acceptance tests for CUB crop-replay calibrated global and class-mean controls."""
from __future__ import annotations

from copy import deepcopy
import json
import math
from pathlib import Path
import subprocess
from types import SimpleNamespace

import numpy as np
import pytest
import torch

from experiments.ravd import losses, objectives, single_diag, single_flip, single_region
from experiments.ravd import single_targets, single_training, teacher, train
from experiments.ravd.data import dataset as ds
from experiments.ravd.gcal_plan import read
from experiments.ravd.replay_class_mean import analysis, checks, controls, development as dev
from experiments.ravd.replay_class_mean import evaluation, inventory, plan, pool
from experiments.ravd.swint_class_mean import evaluation as sw
from tests.ravd._support import make_job
from tests.ravd.test_replay_version_c import BNStudent
from tests.ravd.test_single_diag_training import _tables
from tests.ravd.test_swint_class_mean import write
from tools import gpu_pool


def _diff_keys(a: dict, b: dict) -> set[str]:
    return {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)}


def test_real_registration_and_twenty_derived_configs():
    refs = plan.load()
    assert refs == plan.extract()
    assert plan.PLAN["statistics"]["root"] == 20270815
    assert plan.PLAN["statistics"]["draws"] == 20000
    assert "sha256" not in json.dumps(plan.PLAN)

    paired = list(controls.specs(refs, "paired"))
    anchors = list(controls.specs(refs, "anchors"))
    assert len(paired) == 20
    assert len({c["run_name"] for _, _, c in paired}) == 20
    assert [s for s, _, _ in paired] == ["swint"] * 10 + ["mnv3l"] * 10
    assert len(anchors) == 2 and [s for s, _, _ in anchors] == ["swint", "mnv3l"]

    swint_plan = read(Path("experiments/ravd/swint_class_mean/plan.json"))
    expected_ctrl = swint_plan["targets"]["cub"]["control_targets_path"]
    assert plan.CONTROL_TARGETS_PATH == expected_ctrl

    for student, arm, cfg in paired:
        validated = train.validate_config(deepcopy(cfg))
        assert validated == cfg
        orig = plan.native(refs, student, cfg["seed"])
        if arm == "RepR":
            assert _diff_keys(cfg, orig) == {
                "run_name", "output_dir", "method_params", "replay_class_mean_arm"
            }
            assert cfg["method_params"] == dict(orig["method_params"], global_target="formal_cal")
            assert "control_targets_path" not in cfg
        else:
            assert _diff_keys(cfg, orig) == {
                "run_name", "output_dir", "method_params", "control_targets_path", "replay_class_mean_arm"
            }
            assert cfg["method_params"] == dict(
                orig["method_params"], global_target="formal_cal", replay_target="class_mean"
            )
            assert cfg["control_targets_path"] == expected_ctrl
        assert cfg["dataset"] == "cub"
        assert cfg["method"] == "crop_replay"
        assert cfg["recipe"] == "modern_ft"
        assert cfg["epochs"] == 60
        assert cfg["crop_bn_mode"] == "frozen"
        assert cfg["coef_a"] == plan.COEF_A[student]
        assert cfg["input_resolution"] == (224 if student == "swint" else 352)
        assert cfg["selection_source"] == ("raw" if student == "swint" else "recal")
        assert cfg["val_bn_recal"] is (student == "mnv3l")


def test_thirty_reference_outcomes_recomputed_from_local_evidence():
    refs = plan.load()
    ref_out = analysis.reference_outcomes(refs)
    assert len(ref_out["labels"]) == 5794
    assert len(ref_out["selections"]) == 30
    seen = set()
    for row in ref_out["selections"]:
        key = (row["student"], row["arm"], row["seed"])
        assert key not in seen
        seen.add(key)
        recomputed = float(sw.macro(ref_out["labels"], row["bits"]))
        assert recomputed == row["mr"]
        expected_pct = refs["reference_arms"][row["student"]][row["arm"]][str(row["seed"])]["mr_pct"]
        assert abs(recomputed * 100 - expected_pct) < 1e-10
    assert seen == {(s, a, k) for s in plan.STUDENTS for a in plan.REF_ARMS for k in plan.SEEDS}


@pytest.fixture
def study(tmp_path, monkeypatch):
    work = tmp_path / "work"
    for module in (controls, dev, evaluation, pool):
        monkeypatch.setattr(module, "WORK", work)
    monkeypatch.setattr(dev, "FREEZE", tmp_path / "published/frozen.json")

    refs = deepcopy(plan.load())
    job = make_job(tmp_path, n_train=96, n_val=6, n_test=0)
    manifest_path = Path(job["manifest_path"])
    manifest = dict(read(manifest_path), dataset="cub", scope="development", test_sealed=True)
    write(manifest_path, manifest)
    for key in ("teacher_global_cache", "teacher_view_cache"):
        arrays, meta = teacher.load_cache(job[key])
        teacher.save_cache(
            job[key], arrays, dict(meta, dataset="cub", split_manifest_sha256=ds.file_sha256(manifest_path))
        )
    folds, tau, w, b, _, _, q = _tables(tmp_path, job)
    heads = tmp_path / "oof_heads.npz"
    np.savez(heads, W=w, b=b, tau=tau, **{f"train_indices_{i}": np.flatnonzero(folds != i) for i in range(5)})
    report_path = tmp_path / "teacher_report.json"
    info = dict(read(report_path), tau=tau.tolist(), N_train=96, N_val=6, C=3, D=4,
                encoder_sha256=meta["encoder_sha256"])
    info["artifact_sha256"][heads.name] = ds.file_sha256(heads)
    for key in ("formal_head_path", "teacher_global_cache", "teacher_view_cache"):
        artifact = Path(job[key])
        info["artifact_sha256"][artifact.name] = ds.file_sha256(artifact)
        if key != "formal_head_path":
            sidecar = artifact.with_suffix(".json")
            info["artifact_sha256"][sidecar.name] = ds.file_sha256(sidecar)
    write(report_path, info)

    crop_path, mean_path = tmp_path / "crop.npz", tmp_path / "cub_crop_class_mean.npz"
    local_by_fold = [1.75, 1.75, 1.75, 1.75, 1.75]
    with np.load(crop_path) as z:
        arrays = dict(z)
    crop_meta = dict(
        json.loads(str(arrays["metadata"])),
        teacher_report_sha256=ds.file_sha256(report_path),
        temperature_selection={"selected": "local_lofo", "local_by_fold": local_by_fold},
    )
    np.savez(crop_path, **dict(arrays, metadata=json.dumps(crop_meta)))
    mean_vals, donor_counts = single_targets.compute_crop_class_mean(q, arrays["labels"], folds)
    mean_meta = dict(
        crop_meta,
        kind="crop_class_mean",
        n_train=len(q),
        min_donor_count=int(donor_counts.min()),
        label_source=single_targets.CLASS_MEAN_LABEL_SOURCE,
    )
    np.savez(
        mean_path,
        **dict(arrays, region_targets=mean_vals, donor_counts=donor_counts, metadata=json.dumps(mean_meta)),
    )

    refs["targets"] = dict(
        control_targets_path=str(mean_path),
        control_sha256=ds.file_sha256(mean_path),
        region_sha256=ds.file_sha256(crop_path),
    )

    ids_cal = arrays["image_ids"][ds.epoch_order(96, 17, 1)].reshape(8, 12).tolist()
    for student in plan.STUDENTS:
        pretrained = tmp_path / f"{student}_pretrained.pt"
        pretrained.write_bytes(f"synthetic-{student}".encode())
        scale_path = tmp_path / f"cub_{student}_crop_replay_s17.json"
        tmpl = refs["templates"][student]
        for k in (*train._INPUT_FILES, "image_root"):
            if tmpl[k] is not None:
                tmpl[k] = job[k]
        tmpl["pretrained_state_path"] = str(pretrained)
        tmpl["output_dir"] = str(tmp_path / f"archive_{student}")
        tmpl["region_targets_path"] = str(crop_path)
        tmpl["gradient_scale_path"] = str(scale_path)
        ratio = 4.0 * plan.COEF_A[student]
        write(
            scale_path,
            dict(
                seed=17,
                method="crop_replay",
                kd_weight=0.25,
                ratio=ratio,
                scale_inputs=single_training._scale_inputs(tmpl),
                target_sha256=ds.file_sha256(crop_path),
                image_ids=ids_cal,
                initial_state_sha256=f"cal-init-{student}",
                global_norms=[ratio] * 8,
                auxiliary_norms=[1.0] * 8,
            ),
        )
        refs["inputs"][student] = train._provenance(tmpl, torch.device("cpu"))["input_sha256"]
        for seed in plan.SEEDS:
            c = dict(tmpl, seed=seed, run_name=plan.native_name(student, seed))
            rref = refs["runs"][c["run_name"]]
            rref["config_sha256"] = train.config_sha256(c)
            rref["directory"] = str(Path(c["output_dir"]) / c["run_name"])
            rref.pop("epoch1", None)

    refs["official"]["cub"].update(
        manifest=str(tmp_path / "cub_official.json"),
        images=str(tmp_path / "cub_official_images"),
    )

    for module in (controls, dev, evaluation, analysis):
        monkeypatch.setattr(module, "load", lambda: refs)
    return refs


@pytest.mark.parametrize("student", plan.STUDENTS)
def test_cpu_batch_pairing_class_mean_flips_step_and_native_bitwise(study, student):
    nat_cfg = train.validate_config(plan.native(study, student, 101))
    repr_cfg = train.validate_config(controls.config(study, student, "RepR", 101))
    repm_cfg = train.validate_config(controls.config(study, student, "RepM", 101))

    raw_ds = ds.RAVDDataset(nat_cfg, "train")
    with np.load(Path(nat_cfg["formal_head_path"]).with_name("oof_view_logits.npz")) as oof:
        tau = oof["tau_per_image"]
    expected_cal_glob = torch.from_numpy((raw_ds.t_glob.numpy() / tau[:, None]).astype(np.float32))
    assert not torch.equal(expected_cal_glob, raw_ds.t_glob)

    nat_data = single_flip.training_data(nat_cfg, single_training.SingleImageTrainingData(nat_cfg))
    repr_data = single_flip.training_data(repr_cfg, single_training.SingleImageTrainingData(repr_cfg))
    repm_data = single_flip.training_data(repm_cfg, single_training.SingleImageTrainingData(repm_cfg))

    assert torch.equal(nat_data.data.t_glob, raw_ds.t_glob)
    assert torch.equal(repr_data.data.t_glob, expected_cal_glob)
    assert torch.equal(repm_data.data.t_glob, expected_cal_glob)

    labels = [r["label"] for _, r in raw_ds.rows]
    folds = [r["fold"] for _, r in raw_ds.rows]
    expected_means, _ = single_targets.compute_crop_class_mean(
        nat_data.data.targets.numpy(), labels, folds
    )
    assert torch.equal(repm_data.data.targets, torch.from_numpy(expected_means))
    assert not torch.equal(repr_data.data.targets, repm_data.data.targets)

    # Pick indices containing both flipped and unflipped samples at epoch 1, seed 101.
    flipped_idx = next(i for i, img_id in enumerate(raw_ds.image_ids) if single_flip.flipped(101, 1, img_id))
    unflipped_idx = next(i for i, img_id in enumerate(raw_ds.image_ids) if not single_flip.flipped(101, 1, img_id))
    order = np.asarray([flipped_idx, unflipped_idx, (flipped_idx + 1) % len(raw_ds), (unflipped_idx + 1) % len(raw_ds)])

    batch_r = next(iter(ds.make_loader(repr_data, 4, order=order, num_workers=0)))
    batch_m = next(iter(ds.make_loader(repm_data, 4, order=order, num_workers=0)))
    batch_nat = next(iter(ds.make_loader(nat_data, 4, order=order, num_workers=0)))

    assert set(batch_r) == set(batch_m)
    for key in ("views", "crop_views", "y", "t_glob", "row_index"):
        assert torch.equal(batch_r[key], batch_m[key]), key
    assert batch_r["image_ids"] == batch_m["image_ids"]
    assert not torch.equal(batch_r["region_targets"], batch_m["region_targets"])

    # Verify flipped and unflipped samples both hold the exact broadcasted cross-fold class mean across all 9 sites.
    for slot_in_batch, ds_idx in enumerate(order.tolist()):
        single_mean = torch.from_numpy(expected_means[ds_idx])
        assert torch.equal(batch_m["region_targets"][slot_in_batch], single_mean)
        assert all(torch.equal(site, single_mean[0]) for site in batch_m["region_targets"][slot_in_batch])
        assert torch.equal(batch_r["t_glob"][slot_in_batch], expected_cal_glob[ds_idx])
    # Verify horizontal flip was actually applied to the first sample in both RepR and RepM.
    assert torch.equal(batch_r["views"][0], repr_data.data[flipped_idx]["views"].flip(-1))
    assert torch.equal(
        batch_r["region_targets"][0],
        repr_data.data.targets[flipped_idx][list(single_flip.CROP_PERMUTATION)],
    )

    # Verify forward, backward, and one optimizer step succeed on CPU for both RepR and RepM.
    for cfg, batch in ((repr_cfg, batch_r), (repm_cfg, batch_m)):
        torch.manual_seed(101)
        model = BNStudent(3, freeze_bn=False).float()
        model.train()
        before = {k: v.detach().clone() for k, v in model.state_dict().items()}
        optimizer = train._optimizer(model, cfg)
        objective = single_training.training_objective(cfg)
        optimizer.zero_grad(set_to_none=True)
        loss, comps = objective(model, batch, 1)
        assert torch.isfinite(loss) and set(comps) == {"H", "K", "local"}
        loss.backward()
        assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters() if p.requires_grad)
        optimizer.step()
        assert any(not torch.equal(before[k], v) for k, v in model.named_parameters())

    # Verify native crop_replay loss and gradients are bitwise identical to the exact pre-change formula.
    torch.manual_seed(101)
    model_actual = BNStudent(3, freeze_bn=False).float()
    model_actual.train()
    model_ref = deepcopy(model_actual)
    model_ref.train()

    loss_actual, comps_actual = single_training.training_objective(nat_cfg)(model_actual, batch_nat, 1)
    loss_actual.backward()

    # Pre-change reference formula for native crop_replay with crop_bn_mode="frozen":
    out_ref = model_ref(batch_nat["views"])
    bns = [(m, m.training, m.track_running_stats) for m in model_ref.modules()
           if isinstance(m, torch.nn.modules.batchnorm._BatchNorm)]
    for bn, _, _ in bns:
        bn.train(False)
    crop_logits = model_ref(batch_nat["crop_views"].flatten(0, 1).unsqueeze(1))["s_over"].unflatten(0, (4, 9))
    for bn, was_train, was_track in bns:
        bn.track_running_stats = was_track
        bn.train(was_train)
    aux_ref = (losses.TEMPERATURE ** 2) * losses.kl_from_probs(
        batch_nat["region_targets"].detach(), crop_logits, losses.TEMPERATURE
    ).mean()
    glob_ref, comps_glob = objectives.build_objective("A", {"kd_weight": 0.25}, 0, 0)(out_ref, batch_nat, 1)
    loss_ref = glob_ref + nat_cfg["coef_a"] * aux_ref
    loss_ref.backward()

    assert torch.equal(loss_actual, loss_ref)
    assert comps_actual == {**comps_glob, "local": aux_ref.detach().item()}
    for (n1, p1), (n2, p2) in zip(model_actual.named_parameters(), model_ref.named_parameters(), strict=True):
        assert n1 == n2 and torch.equal(p1.grad, p2.grad), n1
    for (n1, b1), (n2, b2) in zip(model_actual.named_buffers(), model_ref.named_buffers(), strict=True):
        assert n1 == n2 and torch.equal(b1, b2), n1


@pytest.mark.parametrize("student", plan.STUDENTS)
def test_rejections_for_bad_calibrations_coefficients_tables_seeds_datasets_and_unregistered(study, student, tmp_path):
    repr_cfg = controls.config(study, student, "RepR", 101)
    repm_cfg = controls.config(study, student, "RepM", 101)

    for cfg in (repr_cfg, repm_cfg):
        for bad in (
            dict(seed=17),
            dict(seed=102),
            dict(dataset="cars", development_only=True),
            dict(dataset="aircraft"),
            dict(run_name="other_name"),
            dict(output_dir=str(tmp_path / "other_out")),
            dict(coef_a=math.nextafter(cfg["coef_a"], math.inf)),
            dict(coef_a=0.4535218419587258),
            dict(crop_bn_mode="batch_stats"),
            dict(gradient_scale_path=str(tmp_path / "wrong_scale.json")),
            dict(method="region_uniform"),
            dict(replay_class_mean_arm="Mc"),
            dict(audit_arm="Mc"),
            dict(swint_class_mean_arm="Mc"),
            dict(cars_calibrated_arm="Mc"),
            dict(unregistered_extra_field=1),
            dict(method_params=dict(cfg["method_params"], global_target="formal_raw")),
        ):
            with pytest.raises(ValueError):
                train.validate_config(dict(cfg, **bad))

        # Stripping replay_class_mean_arm must reject both RepR (global_target on crop_replay)
        # and RepM (replay_target=class_mean + control_targets_path on crop_replay).
        stripped = dict(cfg, run_name="unregistered_run")
        del stripped["replay_class_mean_arm"]
        with pytest.raises(ValueError):
            train.validate_config(stripped)

    # Cross-contaminating RepR and RepM fields must be rejected.
    with pytest.raises(ValueError):
        train.validate_config(dict(repr_cfg, control_targets_path=repm_cfg["control_targets_path"]))
    with pytest.raises(ValueError):
        train.validate_config(dict(repr_cfg, method_params=repm_cfg["method_params"]))
    repm_no_ctrl = dict(repm_cfg)
    del repm_no_ctrl["control_targets_path"]
    with pytest.raises(ValueError):
        train.validate_config(repm_no_ctrl)
    with pytest.raises(ValueError):
        train.validate_config(dict(repm_cfg, control_targets_path=str(tmp_path / "other_mean.npz")))

    # Calibration file tampering must be rejected by check_calibrations for both RepR and RepM.
    scale_path = Path(repr_cfg["gradient_scale_path"])
    good_scale = read(scale_path)
    for bad_scale in (
        dict(good_scale, method="region_uniform"),
        dict(good_scale, replay_target="overview"),
        dict(good_scale, replay_source="deploy_grid"),
        dict(good_scale, deploy_crop_size=176),
        dict(good_scale, ratio=good_scale["ratio"] * 1.01),
        dict(good_scale, target_sha256="0" * 64),
        dict(good_scale, kd_weight=0.5),
    ):
        write(scale_path, bad_scale)
        for cfg in (repr_cfg, repm_cfg):
            with pytest.raises(ValueError):
                single_training.check_calibrations(cfg)
    write(scale_path, good_scale)

    # Class-mean table tampering must be rejected when loading SingleImageTrainingData for RepM.
    mean_path = Path(repm_cfg["control_targets_path"])
    with np.load(mean_path) as z:
        good_mean = dict(z)
    good_meta = json.loads(str(good_mean["metadata"]))

    perturbed_targets = good_mean["region_targets"].copy()
    perturbed_targets[0, 0] = np.roll(perturbed_targets[0, 0], 1)
    bad_counts = good_mean["donor_counts"].copy()
    bad_counts[0] += 1

    for bad_npz in (
        dict(good_mean, region_targets=perturbed_targets),
        dict(good_mean, donor_counts=bad_counts),
        dict(good_mean, metadata=json.dumps(dict(good_meta, kind="crop_donor"))),
        dict(good_mean, metadata=json.dumps(dict(good_meta, label_source="wrong"))),
        dict(good_mean, metadata=json.dumps(dict(good_meta, manifest_sha256="0" * 64))),
    ):
        np.savez(mean_path, **bad_npz)
        with pytest.raises(ValueError):
            single_training.SingleImageTrainingData(repm_cfg)
    np.savez(mean_path, **good_mean)


def _synthetic_outcomes(labels: list[int], profiles: dict[str, dict[str, list[int]]]):
    """Build outcomes and reference_outcomes dicts from per-student, per-arm hit counts per seed."""
    n = len(labels)
    new_sel, ref_sel = [], []
    for student, by_arm in profiles.items():
        for arm, counts in by_arm.items():
            for seed, k in zip(plan.SEEDS, counts, strict=True):
                bits = "1" * k + "0" * (n - k)
                row = dict(student=student, arm=arm, seed=seed, epoch=10,
                           bits=bits, mr=float(sw.macro(labels, bits)))
                (new_sel if arm in plan.NEW_ARMS else ref_sel).append(row)
    return dict(labels=labels, selections=new_sel), dict(labels=labels, selections=ref_sel)


def test_synthetic_analysis_covers_every_section6_verdict(monkeypatch):
    # 4 classes x 15 images = 60 test images so bootstrap intervals and p-values have sharp resolution.
    labels = [c for c in range(4) for _ in range(15)]
    refs = deepcopy(plan.load())
    refs["official"]["cub"].update(
        n_images=len(labels), classes=4, labels_sha256=train._json_sha256(labels)
    )
    monkeypatch.setattr(analysis, "load", lambda: refs)

    # Case A:
    # - swint: RepR >> RepM > Gc and (RepR-RepM) >> (Rc-Mc) -> both_passed_and_amplified
    # - mnv3l: RepR >> RepM > Gc, but Rc-Mc has the exact same gap as RepR-RepM -> both_passed_not_amplified
    out_a, ref_a = _synthetic_outcomes(
        labels,
        {
            "swint": {
                "Gc": [20, 21, 20, 21, 20],
                "Rc": [21, 21, 21, 21, 21],
                "Mc": [20, 20, 20, 20, 20],
                "RepM": [22, 22, 22, 22, 22],
                "RepR": [56, 57, 56, 57, 56],
            },
            "mnv3l": {
                "Gc": [20, 20, 20, 20, 20],
                "Rc": [55, 55, 55, 55, 55],
                "Mc": [22, 22, 22, 22, 22],
                "RepM": [22, 22, 22, 22, 22],
                "RepR": [55, 55, 55, 55, 55],
            },
        },
    )
    res_a = analysis.analyze(out_a, references=ref_a)
    assert len(res_a["families"]["primary"]) == 6
    assert len(res_a["families"]["secondary"]) == 4
    for fam in res_a["families"].values():
        for r in fam:
            assert {"q", "by", "holm", "ci95_pp", "ci90_pp", "p", "decision"} <= set(r)
    v_sw = res_a["verdicts"]["swint"]
    assert v_sw["verdict"] == "both_passed_and_amplified"
    assert v_sw["passes_both_tests"] and v_sw["restrict_claim_to_single_pass"]
    assert v_sw["amplifies_aligned_over_class_mean"] and v_sw["interaction_positive"]

    v_mn = res_a["verdicts"]["mnv3l"]
    assert v_mn["verdict"] == "both_passed_not_amplified"
    assert v_mn["passes_both_tests"] and v_mn["restrict_claim_to_single_pass"]
    assert not v_mn["amplifies_aligned_over_class_mean"] and not v_mn["interaction_positive"]

    # Case B:
    # - swint: RepM >> Gc, while RepR == RepM (unresolved, NOT equivalent) -> class_mean_gain_aligned_unresolved
    # - mnv3l: RepM >> RepR > Gc (RepM-Gc positive, RepR-RepM negative) -> class_mean_gain_over_aligned
    out_b, ref_b = _synthetic_outcomes(
        labels,
        {
            "swint": {
                "Gc": [15, 15, 15, 15, 15],
                "Rc": [16, 16, 16, 16, 16],
                "Mc": [15, 15, 15, 15, 15],
                "RepM": [52, 52, 52, 52, 52],
                "RepR": [52, 52, 52, 52, 52],
            },
            "mnv3l": {
                "Gc": [15, 15, 15, 15, 15],
                "Rc": [16, 16, 16, 16, 16],
                "Mc": [15, 15, 15, 15, 15],
                "RepM": [56, 56, 56, 56, 56],
                "RepR": [30, 30, 30, 30, 30],
            },
        },
    )
    res_b = analysis.analyze(out_b, references=ref_b)
    assert res_b["verdicts"]["swint"]["verdict"] == "class_mean_gain_aligned_unresolved"
    assert res_b["verdicts"]["swint"]["class_mean_gain_without_aligned_advantage"]
    assert res_b["verdicts"]["swint"]["aligned_vs_class_mean_note"] == "unresolved_not_equivalent"
    assert not res_b["verdicts"]["swint"]["passes_both_tests"]

    assert res_b["verdicts"]["mnv3l"]["verdict"] == "class_mean_gain_over_aligned"
    assert res_b["verdicts"]["mnv3l"]["class_mean_gain_without_aligned_advantage"]
    assert res_b["verdicts"]["mnv3l"]["aligned_vs_class_mean_note"] == "negative"
    assert not res_b["verdicts"]["mnv3l"]["passes_both_tests"]

    # Case C: all arms tied / unresolved -> other_observed
    out_c, ref_c = _synthetic_outcomes(
        labels,
        {s: {a: [30, 30, 30, 30, 30] for a in plan.ARMS} for s in plan.STUDENTS},
    )
    res_c = analysis.analyze(out_c, references=ref_c)
    for student in plan.STUDENTS:
        assert res_c["verdicts"][student]["verdict"] == "other_observed"
        assert not res_c["verdicts"][student]["passes_both_tests"]
        assert not res_c["verdicts"][student]["class_mean_gain_without_aligned_advantage"]

    # Reject malformed outcomes (wrong label order, missing arm/seed, invalid epoch, leaked fields).
    with pytest.raises(ValueError):
        analysis.analyze(dict(out_a, labels=labels[::-1]), references=ref_a)
    with pytest.raises(ValueError):
        analysis.analyze(dict(out_a, selections=out_a["selections"][:-1]), references=ref_a)
    leaked = deepcopy(out_a)
    leaked["selections"][0]["image_ids"] = ["0"]
    with pytest.raises(ValueError):
        analysis.analyze(leaked, references=ref_a)


def test_preflight_lists_all_missing_items_and_epoch1_comparison(study):
    # Remove one calibration file and corrupt the class-mean table; inspect_server must report all gaps together.
    Path(study["templates"]["swint"]["gradient_scale_path"]).unlink()
    Path(study["targets"]["control_targets_path"]).write_bytes(b"corrupt")
    with pytest.raises(ValueError) as exc:
        inventory.inspect_server(study, replay=True)
    msg = str(exc.value)
    for expected_piece in (
        "cub_swint_crop_replay_s17.json",
        "cub_crop_class_mean.npz",
        "w8_cub_dinov2_swint_crop_replay_s101",
        "bnfix_val_recal_cub_dinov2_mnv3l_crop_replay_s101",
        "cub_official.json",
    ):
        assert expected_piece in msg

    # Verify compare_epoch1 skips val_metrics_raw on Swin-T and any field absent in an older archive with explanation.
    sw_cfg = plan.native(study, "swint", 101)
    ep1 = dict(
        epoch=1,
        order_sha256=ds.order_sha256(ds.epoch_order(4994, 101, 1)),
        steps=416,
        samples=4992,
        lr_head=0.001,
        lr_encoder=0.0001,
        loss_components={"total": 4.0, "H": 2.5, "K": 1.8, "local": 2.2},
        val_metrics={"macro_recall": 0.55, "accuracy": 0.55, "nll": 1.5},
    )
    archived_without_lr = {k: v for k, v in ep1.items() if k != "lr_head"}
    cmp_res = checks.compare_epoch1(sw_cfg["run_name"], sw_cfg, "init1", ep1, "init1", archived_without_lr)
    assert any("lr_head (absent from archived history)" in s for s in cmp_res["skipped_fields"])
    assert any("val_metrics_raw" in s for s in cmp_res["skipped_fields"])
    with pytest.raises(ValueError, match="loss_components"):
        checks.compare_epoch1(
            sw_cfg["run_name"], sw_cfg, "init1",
            dict(ep1, loss_components=dict(ep1["loss_components"], local=2.3)),
            "init1", ep1,
        )


def test_pool_ordering_nonfinite_retry_and_workflow_gates(study, tmp_path, monkeypatch):
    specs = dev.queue(study, "paired", create=True)
    jobs = gpu_pool.load_pool_jobs([dev.WORK / "paired.json"], [], [], order="fifo",
                                   memory_overrides=pool.PEAK_MIB)
    assert [j["run_name"] for j in jobs] == [c["run_name"] for _, _, c in specs]
    assert all("swint" in j["run_name"] for j in jobs[:10])
    assert all("mnv3l" in j["run_name"] for j in jobs[10:])
    # Reservations cover the measured peaks and fit two jobs per free L40.
    assert all(j["default_peak_mib"] >= (14664 if "swint" in j["run_name"] else 12676) for j in jobs)

    # Busy or locked cards stay in the pool and receive jobs as soon as they become available.
    policy = gpu_pool.PoolPolicy(order="fifo")
    waiting, placed = list(jobs), {g: [] for g in range(4)}
    free = {0: 1500, 1: 1500, 2: 45300, 3: 45300}
    locked = {0: True, 1: True, 2: True, 3: False}

    def fill():
        while True:
            states = [gpu_pool.GpuAvailability(
                g, f"GPU-{g}", free[g] - sum(r for _, r in placed[g]), sum(j["load_weight"] for j, _ in placed[g]),
                len(placed[g]), int(free[g] < 45300), 45300 - free[g], 0.0, False, locked[g]) for g in range(4)]
            choice = gpu_pool.select_launch(waiting, states, policy, lambda j: j["default_peak_mib"])
            if choice is None:
                return
            gpu, job, reserved, _ = choice
            placed[gpu.gpu].append((job, reserved))
            waiting.remove(job)

    fill()
    assert {g: len(p) for g, p in placed.items()} == {0: 0, 1: 0, 2: 2, 3: 0}
    free[0], free[1], locked[3] = 45300, 20000, True
    fill()
    assert {g: len(p) for g, p in placed.items()} == {0: 2, 1: 1, 2: 2, 3: 2}

    # Nonfinite runs retry at most once and never pause sibling crop_replay runs.
    runner = pool.CarsPool(jobs, dev.WORK / "paired", gpu_pool.PoolPolicy(order="fifo"))
    nan_jobs = jobs[:2]
    for j in nan_jobs:
        j.update(status="nan", attempts=[dict(status="nan")])
        write(Path(j["output_dir"]) / j["run_name"] / "run_record.json", {"status": "nan"})
    assert len(runner._waiting_jobs()) == 20
    for j in nan_jobs:
        j.update(status="nan")
        j["attempts"].append(dict(status="nan"))
    assert len(runner._waiting_jobs()) == 18 and all(j["status"] == "failed" for j in nan_jobs)
    assert not any(j["status"] == "paused_nan" for j in jobs)

    # Inference is strictly blocked before published freeze and verification.
    def forbidden(*args, **kwargs):
        pytest.fail("GPU or official prediction accessed before freeze verification")

    monkeypatch.setattr(evaluation, "l40", forbidden)
    monkeypatch.setattr(evaluation, "predict", forbidden)
    with pytest.raises(ValueError, match="published freeze"):
        evaluation.collect(0)
    for action in ("replay", "anchors", "paired", "freeze"):
        with pytest.raises(ValueError, match="prepare required"):
            dev.develop(action, (0,), 0)

    # Verify shell script stops on first failure.
    fake = tmp_path / "python"
    log = tmp_path / "commands"
    fake.write_text(f'#!/bin/sh\necho "$3" >> "{log}"\nexit 9\n')
    fake.chmod(0o755)
    monkeypatch.setenv("PYTHON", str(fake))
    assert subprocess.run(["bash", "tools/run_replay_class_mean.sh", "check"]).returncode == 9
    assert log.read_text().splitlines() == ["replay"]


def test_end_to_end_freeze_verify_and_anonymous_export(study, monkeypatch):
    scales = {s: study["inputs"][s]["gradient_scale_path"] for s in plan.STUDENTS}
    pre = dict(commit="parent", code="synthetic", archives={}, scales=scales)
    monkeypatch.setattr(dev, "precheck", lambda *a, **kw: pre)
    monkeypatch.setattr(dev, "published", lambda: "parent")

    # Populate synthetic archive records for all 10 native crop_replay runs and 2 epoch-1 anchors.
    n = 4994
    for student in plan.STUDENTS:
        for seed in plan.SEEDS:
            nat = plan.native(study, student, seed)
            pairing = study["pairing"][student][str(seed)]
            hist = []
            for ep in range(1, 61):
                metrics = dict(macro_recall=0.80 if ep in (4, 9) else 0.50, accuracy=0.50, nll=0.9)
                h = dict(
                    epoch=ep, val_metrics=metrics, steps=n // 12, samples=(n // 12) * 12,
                    loss_components=dict(total=0.4, H=0.2, K=0.1, local=0.3),
                    order_sha256=ds.order_sha256(ds.epoch_order(n, seed, ep)),
                    lr_head=0.001 / ep, lr_encoder=0.0001 / ep,
                )
                if nat["val_bn_recal"]:
                    h["val_metrics_raw"] = dict(metrics, macro_recall=0.45)
                hist.append(h)
            # Align synthetic order with registered Gc pairing order for the audit test.
            info = checks.history_summary(hist, nat)
            pairing["order"] = info["order"]
            study["runs"][nat["run_name"]]["order"] = info["order"]
            entry = dict(info, initial=pairing["initial"])
            if seed == 101:
                entry["epoch1"] = checks.epoch1_summary(hist, nat)
            pre["archives"][nat["run_name"]] = entry

    for student, _, c in dev.queue(study, "anchors", create=True):
        name = c["run_name"]
        folder = dev.WORK / "runs" / "smoke_1" / name
        ref = pre["archives"][plan.native_name(student, 101)]
        write(folder / "config.json", c)
        write(folder / "history.json", [ref["epoch1"]])
        write(
            folder / "run_record.json",
            dict(
                status="smoke_completed", stopped_epoch=1, selected_epoch=1,
                gpu_name="NVIDIA L40", gpu_uuid="GPU-synthetic",
                code_sha256=pre["code"], input_sha256=inventory.inputs(study, c),
                config_sha256=train.config_sha256(c), initial_state_sha256=ref["initial"],
            ),
        )
        torch.save(dict(epoch=1, model_state_dict={"w": torch.ones(1)}), folder / "selected.pt")

    pool_jobs = []
    for student, arm, c in dev.queue(study, "paired", create=True):
        name, seed = c["run_name"], c["seed"]
        folder = dev.WORK / "runs" / name
        pairing = study["pairing"][student][str(seed)]
        hist = []
        for ep in range(1, 61):
            metrics = dict(macro_recall=0.82 if ep in (5, 11) else 0.50, accuracy=0.50, nll=0.8)
            h = dict(
                epoch=ep, val_metrics=metrics, steps=n // 12, samples=(n // 12) * 12,
                loss_components=dict(total=0.35, H=0.2, K=0.1, local=0.25),
                order_sha256=ds.order_sha256(ds.epoch_order(n, seed, ep)),
                lr_head=0.001 / ep, lr_encoder=0.0001 / ep,
            )
            if c["val_bn_recal"]:
                h["val_metrics_raw"] = dict(metrics, macro_recall=0.40)
            hist.append(h)
        write(folder / "config.json", c)
        write(folder / "history.json", hist)
        write(
            folder / "run_record.json",
            dict(
                status="completed", selected_epoch=5, gpu_name="NVIDIA L40",
                code_sha256=pre["code"], input_sha256=inventory.inputs(study, c),
                config_sha256=train.config_sha256(c), initial_state_sha256=pairing["initial"],
            ),
        )
        torch.save(dict(epoch=5, model_state_dict={"w": torch.ones(1)}), folder / "selected.pt")
        if c["val_bn_recal"]:
            for suffix in ("", "_recal"):
                np.savez(folder / f"val_predictions_selected{suffix}.npz", fused_probs=np.eye(3))
        pool_jobs.append(
            dict(
                run_name=name, status="completed", config_sha256=train.config_sha256(c),
                attempts=[dict(status="completed", gpu_uuid="GPU-synthetic")],
            )
        )
    write(dev.WORK / "paired" / "pool_state.json", dict(jobs=pool_jobs, stop_signal=None))
    write(dev.WORK / "precheck.json", pre)
    write(dev.WORK / "anchor_audit.json", dev.audit_anchors(study, pre))
    write(dev.WORK / "paired_audit.json", dev.audit_paired(study, pre))

    spec = study["official"]["cub"]
    labels = [0, 1, 2]
    ids = ["priv-0", "priv-1", "priv-2"]
    write(
        Path(spec["manifest"]),
        dict(
            dataset="cub", class_names=["a", "b", "c"],
            records=[dict(split="test", label=i, image_id=x) for i, x in enumerate(ids)],
        ),
    )
    spec.update(
        classes=3, n_images=3,
        labels_sha256=train._json_sha256(labels),
        manifest_sha256=ds.file_sha256(spec["manifest"]),
    )
    replay_results = {}
    for student in plan.STUDENTS:
        name = plan.native_name(student, 101)
        ref = study["runs"][name]
        spec["replay"][student].update(correct=2, mr_pct=50.0)
        rec_path = dev.WORK / "preflight" / name / "run_record.json"
        write(
            rec_path,
            dict(
                commit="parent", run_name=name, epoch=ref["selected_epoch"], gpu="GPU-fake",
                mr=0.5, config_sha256=ref["config_sha256"],
                checkpoint_sha256=ref["checkpoint_sha256"], manifest_sha256=spec["manifest_sha256"],
            ),
        )
        replay_results[name] = dict(mr_pct=50.0, correct=2, receipt=ds.file_sha256(rec_path))
    write(dev.WORK / "replay.json", dict(commit="parent", results=replay_results))
    evaluation.require_replay("parent", study)

    dev.develop("freeze", (0,), 0)
    frozen = read(dev.WORK / "frozen.json")
    assert len(frozen["runs"]) == 20 and len(frozen["anchors"]) == 2
    assert not any(k in json.dumps(frozen) for k in ("mr_pct", "official", "bits", "correct"))

    write(dev.FREEZE, frozen)
    (dev.WORK / "frozen.json").write_bytes(dev.FREEZE.read_bytes())
    monkeypatch.setattr(dev, "published", lambda: "published")
    diff = "A\texperiments/ravd/replay_class_mean/frozen.json"
    monkeypatch.setattr(
        dev, "git", lambda cmd, *a: {"diff": diff, "rev-parse": "parent", "rev-list": "published parent"}[cmd]
    )
    assert dev.verify() == ("published", frozen)
    write(dev.WORK / "verified.json", {"commit": "published"})

    for row in frozen["runs"]:
        dest = dev.WORK / "inference" / row["run_name"]
        dest.mkdir(parents=True)
        pred_file = dest / "test_predictions_selected.npz"
        np.savez(pred_file, labels=labels, image_ids=ids, fused_probs=np.eye(3))
        write(
            dest / "run_record.json",
            dict(
                commit="published", run_name=row["run_name"], epoch=5,
                config_sha256=row["config_sha256"], checkpoint_sha256=row["checkpoint_sha256"],
                manifest_sha256=spec["manifest_sha256"],
                prediction_sha256=ds.file_sha256(pred_file), gpu="GPU-fake", mr=1.0,
            ),
        )
    outcomes = evaluation.collect()
    assert outcomes["labels"] == labels and len(outcomes["selections"]) == 20
    assert "priv-" not in json.dumps(outcomes)

    # Breaking Gc pairing on a completed run must fail audit_paired.
    bad_rec = dev.WORK / "runs" / frozen["runs"][-1]["run_name"] / "run_record.json"
    write(bad_rec, dict(read(bad_rec), initial_state_sha256="unpaired-with-Gc"))
    with pytest.raises(ValueError, match="unpaired"):
        dev.audit_paired(study, pre)


@pytest.mark.parametrize("visible, reported, expected", [
    ("GPU-pinned", None, "GPU-pinned"),       # PyTorch 2.4 does not expose the UUID
    ("GPU-pinned", "GPU-torch", "GPU-torch"),
    ("GPU-a,GPU-b", None, None),
    ("2", None, None),
])
def test_run_record_names_the_pinned_gpu(monkeypatch, visible, reported, expected):
    properties = SimpleNamespace(name="NVIDIA L40", **({"uuid": reported} if reported else {}))
    monkeypatch.setattr(torch.cuda, "get_device_properties", lambda device: properties)
    monkeypatch.setattr(train, "file_sha256", lambda path: "digest")
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", visible)
    config = dict({key: "file.npz" for key in train._INPUT_FILES}, method_params={})
    record = train._provenance(config, torch.device("cuda:0"))
    assert (record["gpu_name"], record["gpu_uuid"]) == ("NVIDIA L40", expected)
