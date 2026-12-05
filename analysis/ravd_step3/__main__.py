"""Analyze the registered RAVD matrix in its server WORK directory."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from experiments.ravd.evaluate import write_json
from . import retries
from .matrix import Matrix
from .mechanism import mechanism
from .predictions import Inputs, generate_test, stop_rule
from .report import assemble, confirmation, write_text
from .statistics import confirm, h3


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    for command, help_text in (
        ("collect", "audit all registered training runs and write collect.json"),
        ("retries", "audit registered retry attempts and write retries.json and retries.md"),
        ("stop-rule", "compute the validation decision and paired seed differences"),
        ("generate-test", "evaluate authorized selected checkpoints on the frozen official test split"),
        ("confirm", "compute the frozen test comparisons and architecture directions"),
        ("h3", "compare paired regional gains across teachers"),
        ("mechanism", "measure pixel occlusion agreement, error flows and CUB part strata"),
        ("report", "assemble verified analysis products into Markdown"),
    ):
        p = commands.add_parser(command, help=help_text, description=help_text)
        p.add_argument("--work", type=Path, required=True, help="matrix work directory or run root")
        p.add_argument("--preregistration", type=Path, required=True, help="canonical v3 preregistration JSON")
        p.add_argument("--out-dir", type=Path, help="product directory (default WORK/analysis/ravd_step3)")
        if command == "retries":
            p.add_argument("--retry-ledger", type=Path, action="append", default=[], metavar="PATH",
                           help="run_name-keyed previous-attempt ledger (repeatable)")
        if command not in ("collect", "retries", "stop-rule"):
            p.add_argument("--frozen", type=Path, help="v3 frozen test configuration")
            p.add_argument("--unlock", type=Path, help="matching TEST_UNLOCK file")
            p.add_argument("--test-manifest", action="append", default=[], metavar="DATASET=PATH",
                           help="registered full test manifest when the training config uses a development manifest")
            if command in ("generate-test", "mechanism"):
                p.add_argument("--test-image-root", action="append", default=[], metavar="DATASET=DIR",
                               help="local root for official images when development images are staged separately")
        if command in ("h3", "mechanism", "report"):
            p.add_argument("--split", choices=("val", "test"), default="val")
        if command in ("mechanism", "generate-test"):
            p.add_argument("--device", default="cuda:0")
            p.add_argument("--num-workers", type=int, default=4)
        if command == "generate-test":
            p.add_argument("--run", action="append", help="evaluate just this registered run (repeatable)")
        if command == "mechanism":
            p.add_argument("--batch-size", type=int, default=16, help="inference batch size")
            p.add_argument("--hub-dir", type=Path, help="local DINOv2 source tree for test teacher features")
            p.add_argument("--teacher-weights", type=Path, help="local fitted encoder weights for test features")
            p.add_argument("--cub-root", type=Path, help="CUB annotation root, defaults to the job's image_root")
    return cli


def dataset_paths(entries, matrix):
    paths = {}
    for entry in entries:
        dataset, sep, path = entry.partition("=")
        if not sep or not path or dataset not in matrix.reg["datasets"] or dataset in paths:
            raise ValueError(f"expected a distinct registered DATASET=PATH, got {entry!r}")
        paths[dataset] = Path(path).resolve()
    return paths


def run(args):
    cmd = args.command
    out = (args.out_dir or Path(args.work).resolve() / "analysis" / "ravd_step3").resolve()
    if cmd == "retries":
        product = retries.audit(args.work, args.preregistration, args.retry_ledger, out)
        out.mkdir(parents=True, exist_ok=True)
        path = out / "retries.json"
        write_json(path, product)
        write_text(out / "retries.md", retries.markdown(product["result"]))
        print(path)
        return int(bool(product["result"]["issues"]))
    matrix = Matrix(args.work, args.preregistration)
    inputs, split = None, None
    if cmd != "collect":
        split = "test" if cmd in ("generate-test", "confirm") else getattr(args, "split", "val")
        inputs = Inputs(matrix, split, frozen=getattr(args, "frozen", None), unlock=getattr(args, "unlock", None),
                        test_manifests=dataset_paths(getattr(args, "test_manifest", ()), matrix),
                        test_image_roots=dataset_paths(getattr(args, "test_image_root", ()), matrix))
    if getattr(args, "num_workers", 0) < 0 or getattr(args, "batch_size", 1) < 1:
        raise ValueError("num-workers must be nonnegative and batch-size must be positive")
    if getattr(args, "device", "").startswith("cuda"):
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    out.mkdir(parents=True, exist_ok=True)
    stem = f"{cmd}-{split}" if cmd in ("h3", "mechanism", "report") else cmd
    if cmd == "report":
        path = out / f"{stem}.md"
        write_text(path, assemble(inputs, out))
        print(path)
        return 0
    if cmd == "collect":
        result = matrix.inventory()
    elif cmd == "stop-rule":
        result = stop_rule(inputs)
    elif cmd == "generate-test":
        result = generate_test(inputs, args.device, args.num_workers, args.run)
    elif cmd == "confirm":
        result = confirm(inputs)
    elif cmd == "h3":
        result = h3(inputs)
    else:
        with TemporaryDirectory(dir=out) as stage:
            result = mechanism(inputs, stage, args.device, args.num_workers, args.batch_size,
                               args.hub_dir, args.teacher_weights, args.cub_root)
            for dataset in result["datasets"].values():
                raw = Path(dataset["raw"])
                dataset["raw"] = str(raw.replace(out / raw.name))
    path = out / f"{stem}.json"
    write_json(path, {"kind": cmd, "split": split, "preregistration": str(matrix.path),
                      "preregistration_digest": matrix.digest, "frozen_digest": inputs.frozen_digest if inputs else None,
                      "sources": inputs.sources if inputs else {}, "result": result})
    if cmd == "confirm":
        write_text(out / "confirm.md", "\n\n".join(confirmation(result, path)))
    print(path)
    return int(cmd == "collect" and bool(matrix.issues))


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        return run(args)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, AssertionError) as exc:
        print(f"{args.command}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
