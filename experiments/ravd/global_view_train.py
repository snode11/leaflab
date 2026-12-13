"""Run selected CUB full-frame students on one physical L40 in a separate workspace."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage1", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--gpu", type=int, required=True)
    parser.add_argument("--runs", nargs="+", help="Stage 1 run names to execute in order")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--eval-workers", type=int, default=8)
    args = parser.parse_args()
    os.environ.update(CUDA_DEVICE_ORDER="PCI_BUS_ID", CUDA_VISIBLE_DEVICES=str(args.gpu),
                      CUBLAS_WORKSPACE_CONFIG=":4096:8")
    import torch
    from . import train
    from .global_teacher_view import check, read
    from .global_view_development import controls, variant

    check(torch.cuda.device_count() == 1 and torch.cuda.get_device_name(0) == "NVIDIA L40", "L40 required")
    jobs, _ = controls(read(args.stage1), "cub")
    configs = {c["run_name"]: variant(c) for c in jobs.values()}
    names = args.runs or sorted(configs)
    check(len(set(names)) == len(names) and set(names) <= configs.keys(), "invalid CUB run subset")
    root = (args.work / ("smoke" if args.smoke else "runs")).resolve()
    check(not root.is_relative_to(Path(__file__).resolve().parents[2]), "use a separate workspace")
    for c in configs.values():
        native = Path(c["output_dir"]).resolve()
        check(not root.is_relative_to(native), "native output directory")
    output = root / "smoke_1" if args.smoke else root
    check(all(not (output / n).exists() and not (output / n).is_symlink() for n in names),
          "refusing to overwrite a run")

    def log(row):
        print(json.dumps(row, allow_nan=False), flush=True)

    for name in names:
        record = train.run_training(configs[name], device="cuda:0", run_root=root,
                                    stop_after=1 if args.smoke else None,
                                    eval_num_workers=args.eval_workers, epoch_callback=log)
        check(record["status"] == ("smoke_completed" if args.smoke else "completed"), name)


if __name__ == "__main__":
    main()
