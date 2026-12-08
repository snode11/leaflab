"""Smoke gate for EfficientNet-B0 E4: 49-layer BN crop audit and segmented resume checks."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import torch

from experiments.ravd import bn_recal, students, train
from experiments.ravd.evaluate import write_json
from .bn_diagnostic import read
from .bnfix_checks import check_history, compare_segmented, tensor_bytes
from .effb0_e4_jobs import EFFB0_BN_LAYERS, checked_config, load_jobs


class EffB0CropAudit:
    fields = ("running_mean", "running_var", "num_batches_tracked")

    def __init__(self, *, expect_training: bool, expected_layers: int = EFFB0_BN_LAYERS):
        self.expect_training = expect_training
        self.expected_layers = expected_layers
        self.forwards = 0
        self.layers: list[str] = []
        self.differences: list[list] = []
        self.initial_tracked: dict[str, int] = {}

    def attach(self, model, crop_batch: int):
        layers = [(n, m) for n, m in model.named_modules() if isinstance(m, torch.nn.modules.batchnorm._BatchNorm)]
        self.layers = [n for n, _ in layers]
        if len(layers) != self.expected_layers:
            raise ValueError(f"expected {self.expected_layers} BatchNorm layers, found {len(layers)}")
        self.initial_tracked = {n: int(m.num_batches_tracked) for n, m in layers}
        before = None

        def buffers():
            return [tensor_bytes(getattr(m, field)) for _, m in layers for field in self.fields]

        def is_crop(module, inputs):
            return module is model and module.training and inputs[0].shape[0] == crop_batch

        def capture(module, inputs):
            nonlocal before
            if is_crop(module, inputs):
                if self.expect_training:
                    if not all(m.training for _, m in layers):
                        raise ValueError("a crop BN layer is in evaluation mode under batch_stats")
                else:
                    if any(m.training for _, m in layers):
                        raise ValueError("a crop BN layer is in training mode under frozen")
                before = torch.cat(buffers())

        def compare(module, inputs, output):
            nonlocal before
            if is_crop(module, inputs):
                after = buffers()
                self.forwards += 1
                if not torch.equal(before, torch.cat(after)):
                    for i, (old, new) in enumerate(zip(before.split([t.numel() for t in after]), after)):
                        if not torch.equal(old, new):
                            self.differences.append([self.forwards, layers[i // 3][0], self.fields[i % 3]])
                    raise ValueError(f"crop BN buffers changed: {self.differences}")
                before = None

        model.register_forward_pre_hook(capture)
        model.register_forward_hook(compare)
        return model

    def report(self) -> dict:
        return {
            "expected_training": self.expect_training,
            "layer_count": len(self.layers),
            "layers": self.layers,
            "buffers": self.fields,
            "crop_forwards": self.forwards,
            "buffer_comparisons": self.forwards * len(self.layers) * len(self.fields),
            "differences": self.differences,
        }


def _segment_worker(cfg, root, end, device, workers):
    bn_recal.development_images(cfg, "val")
    trained_epochs = []
    record = train.run_training(
        cfg, run_root=root, through_epoch=end, device=device, num_workers=workers,
        student_factory=students.build_student,
        epoch_callback=lambda h: trained_epochs.append(h["epoch"]),
    )
    if record["status"] != "in_progress" or trained_epochs != [end]:
        raise ValueError(f"through_epoch={end}: {record['status']}, trained epochs {trained_epochs}")
    check_history(read(root / cfg["run_name"] / "history.json"), end)


def _spawn_segment(config, root, end, device, workers):
    subprocess.run(
        [sys.executable, "-m", "analysis.ravd_replay.effb0_e4_smoke", "--segment-worker",
         str(config), str(root), str(end), str(device), str(workers)],
        check=True,
    )


def _segmented_pair(uninterrupted, root, device, workers, launch=_spawn_segment):
    if torch.device(device).type == "cuda":
        torch.cuda.empty_cache()
    for end in (1, 2):
        launch(uninterrupted / "config.json", root, end, device, workers)
    return {"run": uninterrupted.name, "through_epoch": [1, 2],
            **compare_segmented(uninterrupted, root / uninterrupted.name)}


def _check(fn, *args):
    try:
        return {"passed": True, **fn(*args)}
    except Exception as error:
        return {"passed": False, "error": f"{type(error).__name__}: {error}"}


def smoke(manifest: Path, work: Path, device: str, workers: int, epochs: int = 2,
          *, student_factory=students.build_student, expected_bn_layers: int = EFFB0_BN_LAYERS,
          launch_segment=_spawn_segment) -> dict:
    work.mkdir(parents=True, exist_ok=True)
    report: dict = {"passed": False, "epochs": epochs, "arms": {}, "segmented": {}}
    audit_batch = EffB0CropAudit(expect_training=True, expected_layers=expected_bn_layers)
    audit_frozen = EffB0CropAudit(expect_training=False, expected_layers=expected_bn_layers)
    try:
        rows = [r for r in load_jobs(manifest) if (r["dataset"], r["seed"]) == ("aircraft", 101)]
        if len(rows) != 4:
            raise ValueError(f"expected 4 aircraft seed-101 arms for smoke check, found {len(rows)}")
        with TemporaryDirectory(dir=work) as temp:
            root = Path(temp)

            def run(cfg, factory=student_factory, *, stop_after=epochs):
                bn_recal.development_images(cfg, "val")
                rec = train.run_training(cfg, run_root=root, stop_after=stop_after, device=device,
                                         num_workers=workers, student_factory=factory)
                if rec["status"] != "smoke_completed" or rec["stopped_epoch"] != stop_after:
                    raise ValueError(f"smoke training incomplete: {cfg['run_name']}")
                return root / f"smoke_{stop_after}" / cfg["run_name"]

            for row in rows:
                cfg = checked_config(manifest, row)
                label = f"{row['arm']}/{row['group']}"
                if row["group"] == "crop_bn_batch":
                    new = run(cfg, lambda **kw: audit_batch.attach(student_factory(**kw), 9 * cfg["batch_size"]))
                    audit = audit_batch
                elif row["arm"] == "crop_replay":
                    new = run(cfg, lambda **kw: audit_frozen.attach(student_factory(**kw), 9 * cfg["batch_size"]))
                    audit = audit_frozen
                else:
                    new = run(cfg)
                    audit = None
                history = read(new / "history.json")
                check_history(history, epochs)
                steps = sum(h["steps"] for h in history)
                if audit is not None:
                    if not steps or audit.forwards != steps:
                        raise ValueError(f"{label}: checked {audit.forwards} of {steps} crop forwards")
                    last_state = torch.load(new / "last.pt", map_location="cpu", weights_only=True)["model_state_dict"]
                    bad = [n for n, init in audit.initial_tracked.items()
                           if int(last_state[f"{n}.num_batches_tracked"]) - init != steps]
                    if bad:
                        raise ValueError(f"{label}: overview BN update count mismatch: {bad[:5]}")
                report["arms"][label] = {"passed": True, "epochs": len(history), "steps": steps}
                if row["arm"] in ("G_modern", "crop_replay") and row["group"] in ("raw", "val_recal"):
                    uninterrupted = new if epochs == 2 else run(cfg, stop_after=2)
                    seg_root = root / f"segments_{row['arm']}"
                    report["segmented"][label] = _check(_segmented_pair, uninterrupted, seg_root,
                                                        device, workers, launch_segment)
        seg_errors = [f"{k}: {v['error']}" for k, v in report["segmented"].items() if not v["passed"]]
        if seg_errors:
            report["error"] = "\n".join(seg_errors)
        else:
            report["passed"] = True
    except Exception as error:
        report["error"] = f"{type(error).__name__}: {error}"
    finally:
        report["crop_bn_batch"] = audit_batch.report()
        report["crop_bn_frozen"] = audit_frozen.report()
        write_json(work / "smoke.json", report)
    return report


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--segment-worker"]:
        _, config, root, end, device, workers = argv
        _segment_worker(read(config), Path(root), int(end), device, int(workers))
        return 0
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--device", default="cuda:0")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--epochs", type=int, default=2)
    args = p.parse_args(argv)
    if torch.device(args.device).type == "cuda":
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    report = smoke(args.manifest, args.work, args.device, args.workers, args.epochs)
    print(report.get("error", args.work / "smoke.json"))
    return int(not report["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
