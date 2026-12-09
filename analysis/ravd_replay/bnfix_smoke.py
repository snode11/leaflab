"""Gate the Aircraft BN runs on E4 reproduction and epoch-boundary resume."""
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
from .bnfix_checks import check_history, compare_archived_e4, compare_segmented, compare_trajectory, tensor_bytes
from .bnfix_jobs import checked_config, load_jobs


class CropAudit:
    fields = ("running_mean", "running_var", "num_batches_tracked")

    def __init__(self):
        self.forwards = 0
        self.layers = []
        self.differences = []
        self.initial_tracked = {}

    def attach(self, model, crop_batch):
        layers = [(n, m) for n, m in model.named_modules() if isinstance(m, torch.nn.modules.batchnorm._BatchNorm)]
        self.layers = [n for n, _ in layers]
        if len(layers) != 46:
            raise ValueError(f"expected 46 BatchNorm layers, found {len(layers)}")
        self.initial_tracked = {n: int(m.num_batches_tracked) for n, m in layers}
        before = None

        def buffers():
            return [tensor_bytes(getattr(m, field)) for _, m in layers for field in self.fields]

        def is_crop(module, inputs):
            return module is model and module.training and inputs[0].shape[0] == crop_batch

        def capture(module, inputs):
            nonlocal before
            if is_crop(module, inputs):
                if not all(m.training for _, m in layers):
                    raise ValueError("a crop BN layer is in evaluation mode")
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

    def report(self):
        return {"layers": self.layers, "buffers": self.fields, "crop_forwards": self.forwards,
                "buffer_comparisons": self.forwards * len(self.layers) * len(self.fields),
                "differences": self.differences}


def _segment_worker(cfg, root, end, device, workers):
    bn_recal.development_images(cfg, "val")
    trained_epochs = []
    record = train.run_training(cfg, run_root=root, through_epoch=end, device=device, num_workers=workers,
                                student_factory=students.build_student,
                                epoch_callback=lambda h: trained_epochs.append(h["epoch"]))
    if record["status"] != "in_progress" or trained_epochs != [end]:
        raise ValueError(f"through_epoch={end}: {record['status']}, trained epochs {trained_epochs}")
    check_history(read(root / cfg["run_name"] / "history.json"), end)


def _spawn_segment(config, root, end, device, workers):
    subprocess.run([sys.executable, "-m", "analysis.ravd_replay.bnfix_smoke", "--segment-worker",
                    str(config), str(root), str(end), str(device), str(workers)], check=True)


def _segmented_pair(uninterrupted, root, device, workers, launch=_spawn_segment):
    """Train the same configuration in two one-epoch segments, each in its own interpreter."""
    if torch.device(device).type == "cuda":
        # Make the parent's cached training allocations available to the child on the same card.
        torch.cuda.empty_cache()
    for end in (1, 2):
        launch(uninterrupted / "config.json", root, end, device, workers)
    return {"run": uninterrupted.name, "through_epoch": [1, 2],
            **compare_segmented(uninterrupted, root / uninterrupted.name)}


def _comparison(check, *args):
    try:
        return {"passed": True, **check(*args)}
    except Exception as error:
        return {"passed": False, "error": f"{type(error).__name__}: {error}"}


def smoke(manifest, work, device, workers, epochs=2):
    work.mkdir(parents=True, exist_ok=True)
    report = {"passed": False, "epochs": epochs, "pairs": {}}
    audit = CropAudit()
    pairs = report["pairs"]
    originals = {}
    try:
        rows = [r for r in load_jobs(manifest) if (r["dataset"], r["seed"]) == ("aircraft", 101)]
        with TemporaryDirectory(dir=work) as temp:
            root = Path(temp)

            def run(cfg, factory=students.build_student, *, stop_after=epochs):
                bn_recal.development_images(cfg, "val")
                rec = train.run_training(cfg, run_root=root, stop_after=stop_after, device=device,
                                         num_workers=workers, student_factory=factory)
                if rec["status"] != "smoke_completed" or rec["stopped_epoch"] != stop_after:
                    raise ValueError(f"smoke training incomplete: {cfg['run_name']}")
                return root / f"smoke_{stop_after}" / cfg["run_name"]

            for row in rows:
                reference = Path(row["original_last"]).parent
                cfg = checked_config(manifest, row, reference)
                if row["group"] == "val_recal":
                    arm = row["arm"]
                    original_cfg = read(reference / "config.json")
                    old = run(original_cfg)
                    new = run(cfg)
                    pairs[arm] = _comparison(compare_trajectory, old, new, epochs, old / "last.pt")
                    originals[arm] = (reference, old if epochs >= 2 else run(original_cfg, stop_after=2))
                    if arm == "crop_replay":
                        uninterrupted = new if epochs == 2 else run(cfg, stop_after=2)
                        pairs["segmented"] = _comparison(_segmented_pair, uninterrupted, root / "segments",
                                                         device, workers)
                else:
                    new = run(cfg, lambda **kw: audit.attach(students.build_student(**kw), 9 * cfg["batch_size"]))
                    history = read(new / "history.json")
                    check_history(history, epochs)
                    steps = sum(h["steps"] for h in history)
                    if not steps or audit.forwards != steps:
                        raise ValueError(f"checked {audit.forwards} of {steps} crop forwards")
                    last_state = torch.load(new / "last.pt", map_location="cpu", weights_only=True)["model_state_dict"]
                    bad_tracked = [n for n, initial in audit.initial_tracked.items()
                                   if int(last_state[f"{n}.num_batches_tracked"]) - initial != steps]
                    if bad_tracked:
                        raise ValueError(f"overview BN update count mismatch: {bad_tracked[:5]}")
                    report["finite_loss_epochs"] = len(history)
            pairs["archived_e4"] = _comparison(compare_archived_e4, originals)
        errors = [f"{name}: {pair['error']}" for name, pair in pairs.items() if not pair["passed"]]
        if errors:
            report["error"] = "\n".join(errors)
        else:
            report["passed"] = True
    except Exception as error:
        report["error"] = f"{type(error).__name__}: {error}"
    finally:
        report["crop_bn_batch"] = audit.report()
        write_json(work / "smoke.json", report)
    return report


def main(argv=None):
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
