"""Smoke gate for MNv3-L E4 mechanism controls.

Gate 1: Run aircraft region_uniform s101 val_recal for 2 epochs with the new code and require
byte-exact equality of epoch 1-2 loss_components, val_metrics_raw, val_metrics, and epoch-2
model_state_dict against bnfix_val_recal_aircraft_dinov2_mnv3l_region_uniform_s101. Passing Gate 1
authorizes cross-batch pairing with bnfix region_uniform; failure requires rerunning the 10
region_uniform jobs in-batch (--include-region-uniform).

Gate 2: Run vfixed, donor, region_sdd, and G_modern (plus region_uniform when in-batch) on
aircraft s101 for 2 epochs, verifying finite losses/metrics, check_calibrations, vfixed 9-cycle
derangement + multiset preservation, and donor same-class / cross-fold / zero-failure checks.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

import numpy as np
import torch

from experiments.ravd import bn_recal, perms, single_targets, single_training, students, train
from experiments.ravd.evaluate import write_json
from .bn_diagnostic import load_state, read
from .bnfix_checks import check_history, check_numbers, check_states
from .e4_mech_jobs import checked_config, load_jobs

BASELINE_COMMIT = "7702e37"
HISTORY_FIELDS = ("loss_components", "val_metrics_raw", "val_metrics")


def _extract_git_commit(repo_root: Path, commit: str, dest: Path) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    archive = dest / "baseline.tar"
    subprocess.run(
        ["git", "-C", str(repo_root), "archive", "--format=tar", "-o", str(archive), commit],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    code_dir = dest / "code"
    code_dir.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive) as tar:
        tar.extractall(code_dir)
    archive.unlink()
    return code_dir


def _run_baseline_code(code_dir: Path, cfg_path: Path, run_root: Path, *,
                       epochs: int, device: str, workers: int) -> Path:
    script = (
        "import json, pathlib; "
        "from experiments.ravd import bn_recal, students, train; "
        "cfg = json.loads(pathlib.Path(%r).read_text()); "
        "bn_recal.development_images(cfg, 'val'); "
        "rec = train.run_training(cfg, run_root=pathlib.Path(%r), stop_after=%d, "
        "device=%r, num_workers=%d, student_factory=students.build_student); "
        "assert rec['status'] == 'smoke_completed' and rec['stopped_epoch'] == %d, rec"
    ) % (str(cfg_path), str(run_root), epochs, device, workers, epochs)
    env = {**os.environ, "PYTHONPATH": str(code_dir)}
    if torch.device(device).type == "cuda":
        env.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    subprocess.run([sys.executable, "-c", script], check=True, env=env, cwd=str(code_dir))
    cfg = read(cfg_path)
    return run_root / f"smoke_{epochs}" / cfg["run_name"]


def _verify_vfixed_targets(cfg: dict) -> dict:
    data = single_training.SingleImageTrainingData(cfg)
    with np.load(cfg["region_targets_path"], allow_pickle=False) as table:
        orig = torch.from_numpy(table["region_targets"].astype(np.float32, copy=False))
    if data.targets.shape != orig.shape or len(data.image_ids) != len(orig):
        raise ValueError("vfixed region_targets shape differs from original crop targets")
    for i, image_id in enumerate(data.image_ids):
        mapping = perms.nine_cycle(image_id, perms.SALT_VFIXED)
        if not perms.is_single_nine_cycle(mapping) or bool((mapping == np.arange(9)).any()):
            raise ValueError(f"vfixed mapping is not a fixed-point-free 9-cycle for {image_id}")
        expected = orig[i, torch.as_tensor(mapping, dtype=torch.long)]
        if not torch.equal(data.targets[i], expected):
            raise ValueError(f"vfixed target mismatch for {image_id}")
        # Explicitly verify multiset equality with the original 9 targets (via inverse permutation).
        inv = np.argsort(mapping)
        if not torch.equal(data.targets[i, torch.as_tensor(inv, dtype=torch.long)], orig[i]):
            raise ValueError(f"vfixed multiset differs from original targets for {image_id}")
    return {"n_train": len(data.image_ids), "all_deranged_nine_cycles": True, "multiset_preserved": True}


def _verify_donor_targets(cfg: dict) -> dict:
    manifest = read(cfg["manifest_path"])
    rows = [r for r in manifest["records"] if r["split"] == "train"]
    image_ids = [r["image_id"] for r in rows]
    labels = np.asarray([r["label"] for r in rows])
    folds = np.asarray([r["fold"] for r in rows])
    expected_donors = single_targets.select_donors(image_ids, labels, folds)
    with np.load(cfg["region_targets_path"], allow_pickle=False) as orig_table:
        orig = orig_table["region_targets"].astype(np.float32, copy=False)
    with np.load(cfg["control_targets_path"], allow_pickle=False) as donor_table:
        donor_rows = donor_table["donor_rows"]
        donor_ids = donor_table["donor_ids"].tolist()
        donor_targets = donor_table["region_targets"].astype(np.float32, copy=False)
    if len(donor_rows) != len(rows) or not np.array_equal(donor_rows, expected_donors):
        raise ValueError("donor_rows differ from deterministic same-class cross-fold selection")
    for i, d in enumerate(donor_rows.tolist()):
        if not (0 <= d < len(rows)) or d == i:
            raise ValueError(f"invalid self or out-of-range donor at row {i}")
        if labels[d] != labels[i]:
            raise ValueError(f"donor class mismatch at row {i}: receiver={labels[i]}, donor={labels[d]}")
        if folds[d] == folds[i]:
            raise ValueError(f"donor fold collision at row {i}: fold={folds[i]}")
        if donor_ids[i] != image_ids[d]:
            raise ValueError(f"donor_ids mismatch at row {i}")
    if not np.allclose(donor_targets, orig[donor_rows], rtol=1e-6, atol=1e-6):
        raise ValueError("donor region_targets differ from donor rows in crop.npz")
    return {
        "n_train": len(rows),
        "same_class_all": True,
        "other_fold_all": True,
        "donor_match_failures": 0,
    }


def _check_gate1(
    bnfix_ref_dir: Path,
    root: Path,
    *,
    device: str,
    workers: int,
    epochs: int,
    student_factory=students.build_student,
    bnfix_epoch2_pt: Path | None = None,
    bnfix_code_dir: Path | None = None,
    baseline_commit: str = BASELINE_COMMIT,
) -> dict:
    ref_cfg = train.validate_config(read(bnfix_ref_dir / "config.json"))
    if (ref_cfg["dataset"], ref_cfg["method"], ref_cfg["seed"], ref_cfg.get("recipe"),
            ref_cfg.get("val_bn_recal"), ref_cfg.get("selection_source")) != (
            "aircraft", "region_uniform", 101, "modern_ft", True, "recal"):
        raise ValueError(f"unexpected bnfix reference config: {bnfix_ref_dir}")
    ref_history = read(bnfix_ref_dir / "history.json")[:epochs]
    check_history(ref_history, epochs)

    bn_recal.development_images(ref_cfg, "val")
    new_root = root / "gate1_new"
    rec = train.run_training(
        ref_cfg, run_root=new_root, stop_after=epochs, device=device,
        num_workers=workers, student_factory=student_factory,
    )
    if rec["status"] != "smoke_completed" or rec["stopped_epoch"] != epochs:
        raise ValueError(f"gate1 new run incomplete: {rec}")
    new_dir = new_root / f"smoke_{epochs}" / ref_cfg["run_name"]
    new_history = read(new_dir / "history.json")
    check_history(new_history, epochs)
    for a, b in zip(ref_history, new_history):
        for field in HISTORY_FIELDS:
            check_numbers(a[field], b[field], f"gate1 epoch {a['epoch']} {field}")

    new_epoch, new_state = load_state(new_dir / "last.pt")
    if new_epoch != epochs:
        raise ValueError(f"expected epoch-{epochs} new checkpoint, got {new_epoch}")

    ref_state = None
    state_source = None
    if bnfix_epoch2_pt is not None:
        ep, state = load_state(bnfix_epoch2_pt)
        if ep != epochs:
            raise ValueError(f"bnfix_epoch2_pt has epoch {ep}, expected {epochs}")
        ref_state, state_source = state, f"checkpoint:{bnfix_epoch2_pt}"
    elif (bnfix_ref_dir / "last.pt").is_file():
        ep, state = load_state(bnfix_ref_dir / "last.pt")
        if ep == epochs:
            ref_state, state_source = state, f"bnfix_ref_last:{bnfix_ref_dir / 'last.pt'}"

    if ref_state is None:
        code_dir = bnfix_code_dir
        if code_dir is None:
            repo_root = Path(__file__).resolve().parents[2]
            if (repo_root / ".git").exists():
                code_dir = _extract_git_commit(repo_root, baseline_commit, root / "gate1_git")
                state_source = f"git_archive:{baseline_commit}"
        else:
            state_source = f"code_dir:{code_dir}"
        if code_dir is not None:
            ref_run_dir = _run_baseline_code(
                code_dir, bnfix_ref_dir / "config.json", root / "gate1_baseline",
                epochs=epochs, device=device, workers=workers,
            )
            base_history = read(ref_run_dir / "history.json")
            check_history(base_history, epochs)
            for a, b in zip(ref_history, base_history):
                for field in HISTORY_FIELDS:
                    check_numbers(a[field], b[field], f"gate1 baseline epoch {a['epoch']} {field}")
            ep, state = load_state(ref_run_dir / "last.pt")
            if ep != epochs:
                raise ValueError(f"baseline checkpoint has epoch {ep}, expected {epochs}")
            ref_state = state

    if ref_state is None:
        raise ValueError(
            f"cannot obtain epoch-{epochs} bnfix reference state_dict; pass --bnfix-epoch2-pt or --bnfix-code-dir "
            f"(or run inside a git clone containing {baseline_commit})"
        )

    check_states(ref_state, new_state, f"gate1_epoch{epochs}_state_dict")
    return {
        "passed": True,
        "epochs": epochs,
        "history_fields": list(HISTORY_FIELDS),
        "state_tensors": len(new_state),
        "state_source": state_source,
        "reference_run": ref_cfg["run_name"],
    }


def smoke_inputs(manifest: Path) -> dict:
    """Manifest and every job configuration a smoke report was produced for."""
    return {"manifest": read(manifest),
            "configs": {r["config"]: read(manifest.parent / r["config"]) for r in load_jobs(manifest)}}


def _wrap(fn, *args, **kwargs) -> dict:
    try:
        return {"passed": True, **fn(*args, **kwargs)}
    except Exception as error:
        return {"passed": False, "error": f"{type(error).__name__}: {error}"}


def smoke(
    manifest: Path,
    work: Path,
    device: str,
    workers: int,
    epochs: int = 2,
    *,
    bnfix_ref: Path | None = None,
    bnfix_epoch2_pt: Path | None = None,
    bnfix_code_dir: Path | None = None,
    student_factory=students.build_student,
) -> dict:
    work.mkdir(parents=True, exist_ok=True)
    manifest_data = read(manifest)
    include_ru = bool(manifest_data.get("include_region_uniform", False))
    expected_arms = 5 if include_ru else 4
    report: dict = {
        "passed": False,
        "epochs": epochs,
        "include_region_uniform": include_ru,
        "cross_batch_region_uniform_ok": False,
        "gate1_bnfix_region_uniform": None,
        "gate2_mech_arms": {},
    }
    try:
        report["inputs"] = smoke_inputs(manifest)
        rows = [r for r in load_jobs(manifest) if (r["dataset"], r["seed"]) == ("aircraft", 101)]
        if len(rows) != expected_arms:
            raise ValueError(f"expected {expected_arms} aircraft seed-101 arms for smoke check, found {len(rows)}")
        with TemporaryDirectory(dir=work) as temp:
            root = Path(temp)
            if bnfix_ref is not None:
                gate1 = _wrap(
                    _check_gate1,
                    bnfix_ref,
                    root,
                    device=device,
                    workers=workers,
                    epochs=epochs,
                    student_factory=student_factory,
                    bnfix_epoch2_pt=bnfix_epoch2_pt,
                    bnfix_code_dir=bnfix_code_dir,
                )
            elif include_ru:
                gate1 = {"passed": False, "skipped": True,
                         "reason": "in-batch region_uniform mode requested without --bnfix-ref"}
            else:
                gate1 = {"passed": False,
                         "error": "ValueError: --bnfix-ref is required to verify cross-batch region_uniform pairing"}
            report["gate1_bnfix_region_uniform"] = gate1
            report["cross_batch_region_uniform_ok"] = bool(gate1["passed"])

            for row in rows:
                arm = row["arm"]

                def _check_arm(r=row):
                    cfg = checked_config(manifest, r)
                    calibrated = cfg["method"] in single_training.METHODS
                    if calibrated:
                        single_training.check_calibrations(cfg)
                    extra = {}
                    if r["arm"] == "region_uniform_vfixed":
                        extra["vfixed_check"] = _verify_vfixed_targets(cfg)
                    elif r["arm"] == "region_uniform_donor":
                        extra["donor_check"] = _verify_donor_targets(cfg)
                    bn_recal.development_images(cfg, "val")
                    rec = train.run_training(
                        cfg, run_root=root / "gate2", stop_after=epochs,
                        device=device, num_workers=workers, student_factory=student_factory,
                    )
                    if rec["status"] != "smoke_completed" or rec["stopped_epoch"] != epochs:
                        raise ValueError(f"smoke training incomplete: {cfg['run_name']}")
                    out_dir = root / "gate2" / f"smoke_{epochs}" / cfg["run_name"]
                    history = read(out_dir / "history.json")
                    check_history(history, epochs)
                    return {
                        "epochs": len(history),
                        "steps": sum(h["steps"] for h in history),
                        "check_calibrations": calibrated,
                        **extra,
                    }

                report["gate2_mech_arms"][arm] = _wrap(_check_arm)

        gate2_errors = [f"gate2/{arm}: {v['error']}" for arm, v in report["gate2_mech_arms"].items() if not v["passed"]]
        errors = []
        if not include_ru and not report["cross_batch_region_uniform_ok"]:
            errors.append(
                f"gate1: {report['gate1_bnfix_region_uniform'].get('error')} "
                "(regenerate configs with --include-region-uniform to rerun region_uniform in-batch)"
            )
        errors.extend(gate2_errors)
        if errors:
            report["error"] = "\n".join(errors)
        else:
            report["passed"] = True
    except Exception as error:
        report["error"] = f"{type(error).__name__}: {error}"
    finally:
        write_json(work / "smoke.json", report)
    return report


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--bnfix-ref", type=Path,
                   help="completed bnfix_val_recal_aircraft_dinov2_mnv3l_region_uniform_s101 run directory")
    p.add_argument("--bnfix-epoch2-pt", type=Path,
                   help="optional epoch-2 reference checkpoint from bnfix / 7702e37")
    p.add_argument("--bnfix-code-dir", type=Path,
                   help="optional 7702e37 / bnfix codebase directory for epoch-2 state_dict comparison")
    p.add_argument("--device", default="cuda:0")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--epochs", type=int, default=2)
    args = p.parse_args(argv)
    if torch.device(args.device).type == "cuda":
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    report = smoke(
        args.manifest,
        args.work,
        args.device,
        args.workers,
        args.epochs,
        bnfix_ref=args.bnfix_ref,
        bnfix_epoch2_pt=args.bnfix_epoch2_pt,
        bnfix_code_dir=args.bnfix_code_dir,
    )
    print(report.get("error", args.work / "smoke.json"))
    return int(not report["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
