"""Audit and analyze the preregistered RAVD v4 confirmation matrix."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
from zipfile import BadZipFile

from .matrix import Matrix


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    for command, help_text in (
        ("collect", "audit the registered training matrix"),
        ("gate", "compute the registered decision from paired validation predictions"),
        ("generate-test", "evaluate frozen selected checkpoints after authorization"),
        ("confirm", "compute the preregistered official test comparisons"),
        ("report", "write Chinese Markdown and its source data"),
    ):
        p = commands.add_parser(command, help=help_text, description=help_text)
        p.add_argument("--work", type=Path, required=True, help="matrix work directory or run root")
        p.add_argument("--preregistration", type=Path, required=True, help="canonical v4 preregistration JSON")
        p.add_argument("--out-dir", type=Path, help="default WORK/analysis/ravd_v4")
        if command in ("generate-test", "confirm", "report"):
            p.add_argument("--frozen", type=Path, help="v4 frozen configuration")
            p.add_argument("--unlock", type=Path, help="matching TEST_UNLOCK file")
            p.add_argument("--test-manifest", action="append", default=[], metavar="DATASET=PATH")
        if command == "report":
            p.add_argument("--split", choices=("val", "test"), default="val")
        if command == "generate-test":
            p.add_argument("--test-image-root", action="append", default=[], metavar="DATASET=DIR")
            p.add_argument("--device", default="cuda:0")
            p.add_argument("--num-workers", type=int, default=4)
            p.add_argument("--run", action="append", help="restrict generation to a registered run (repeatable)")
    return cli


def run(args):
    from experiments.ravd.evaluate import write_json

    cmd = args.command
    matrix = Matrix(args.work, args.preregistration)
    out = (args.out_dir or matrix.work / "analysis" / "ravd_v4").resolve()
    split, inputs, decision = None, None, None
    if cmd == "collect":
        result = matrix.inventory()
    else:
        split = "test" if cmd in ("generate-test", "confirm") else getattr(args, "split", "val")
        if split == "test":
            from analysis.ravd_step3.__main__ import dataset_paths
            from .predictions import open_test

            inputs, decision = open_test(matrix, args.frozen, args.unlock, dataset_paths(args.test_manifest, matrix),
                                         dataset_paths(getattr(args, "test_image_root", ()), matrix))
        else:
            from analysis.ravd_step3.predictions import Inputs

            inputs = Inputs(matrix, "val")
        if cmd == "generate-test":
            from analysis.ravd_step3.predictions import generate_test

            if args.num_workers < 0:
                raise ValueError("num-workers must be nonnegative")
            if args.device.startswith("cuda"):
                os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
            result = generate_test(inputs, args.device, args.num_workers, args.run)
        elif cmd == "gate":
            from .statistics import gate

            result = gate(inputs)
        else:
            from .statistics import analyze

            result = analyze(inputs, include_matrix=cmd == "report")
            if decision is not None:
                result["gate"] = decision
    stem = f"report-{split}" if cmd == "report" else cmd
    path = out / f"{stem}.json"
    out.mkdir(parents=True, exist_ok=True)
    write_json(path, {"kind": cmd, "split": split, "preregistration": str(matrix.path),
                      "preregistration_digest": matrix.digest, "frozen_digest": inputs.frozen_digest if inputs else None,
                      "sources": inputs.sources if inputs else {}, "result": result})
    if cmd in ("report", "confirm"):
        from analysis.ravd_step3.report import write_text
        from .report import markdown

        write_text(out / f"{stem}.md", markdown(matrix, split, result, path))
    print(out / f"{stem}.md" if cmd == "report" else path)
    return int(cmd == "collect" and bool(matrix.issues))


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        return run(args)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, BadZipFile) as exc:
        print(f"{args.command}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
