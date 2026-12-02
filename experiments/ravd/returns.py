"""Build, reseal, and verify a validation-only RAVD return directory."""
from __future__ import annotations

import argparse
from collections import deque
import csv
import io
import json
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory

import torch

from .data.dataset import file_sha256
from .evaluate import atomic_output, write_json
from .jobs import load_queue, status_counts


_FILES = ("REPORT.md", "SHA256SUMS", "env.json", "jobs.json")
_DIRECTORIES = ("metrics", "predictions", "logs", "diffs")
_DIGEST = r"[0-9a-fA-F]{64}"
_PLACEHOLDER = "（待填写）"


def collect_env() -> dict:
    env = {"hostname": socket.gethostname(), "python_version": platform.python_version(),
           "torch_version": str(torch.__version__), "cuda_version": torch.version.cuda,
           "cudnn_version": torch.backends.cudnn.version(), "gpus": None, "nvidia_smi_error": None}
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=index,name,uuid,driver_version", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=10, check=True)
        gpus = []
        for row in csv.reader(io.StringIO(result.stdout), skipinitialspace=True, strict=True):
            if not row:
                continue
            index, name, uuid, driver = (field.strip() for field in row)
            gpus.append({"index": int(index), "name": name, "uuid": uuid, "driver_version": driver})
        env["gpus"] = gpus
    except subprocess.CalledProcessError as exc:
        env["nvidia_smi_error"] = f"{exc}: {(exc.stderr or exc.stdout or '').strip()}"
    except (OSError, subprocess.TimeoutExpired, ValueError, csv.Error) as exc:
        env["nvidia_smi_error"] = str(exc)
    return env


def _forbidden(name):
    return name.startswith("test_") or name.endswith(".pt")


def _source(path):
    if path.is_symlink() or not path.is_file() or _forbidden(path.name):
        raise ValueError(f"expected a permitted regular source file at {path}")
    return path


def _metrics(directory, config_digest):
    record = json.loads(_source(directory / "run_record.json").read_bytes())
    if "config_sha256" in record and record["config_sha256"] != config_digest:
        raise ValueError(f"{directory}: run_record config_sha256 differs from jobs.json")
    history = json.loads(_source(directory / "history.json").read_bytes())
    epochs = [{k: row[k] for k in ("epoch", "val_metrics", "loss_components")} for row in history]
    selected = record.get("selected_epoch")
    selected_metrics = None
    if selected is not None:
        matches = [row["val_metrics"] for row in epochs if row["epoch"] == selected]
        if len(matches) != 1:
            raise ValueError(f"{directory}: selected_epoch {selected} must identify one history row")
        selected_metrics = matches[0]
    return {"run_record": record, "history": epochs, "selected_epoch": selected,
            "selected_val_metrics": selected_metrics}


def _collect_job(queue, job, bundle, missing_predictions):
    name = job["run_name"]
    directory = queue.output_dir / name
    if directory.is_symlink():
        raise ValueError(f"symlinked run directory: {directory}")
    prediction = directory / "val_predictions_selected.npz"
    record = directory / "run_record.json"
    if name.startswith("test_") and (record.exists() or prediction.exists() or job["attempts"]):
        raise ValueError(f"run_name {name!r} would produce forbidden test_ files")
    if record.exists() or record.is_symlink():
        write_json(bundle / "metrics" / f"{name}.json", _metrics(directory, job["config_sha256"]))
    if prediction.exists() or prediction.is_symlink():
        shutil.copyfile(_source(prediction), bundle / "predictions" / f"{name}.npz")
    else:
        missing_predictions.append(f"predictions/{name}.npz")
    for number, attempt in enumerate(job["attempts"], 1):
        filename = f"{name}.attempt{number}.log"
        log = queue.directory / "logs" / filename
        if log.parent.is_symlink() or Path(attempt["log_path"]) != log:
            raise ValueError(f"unexpected attempt log path for {filename}")
        dest = bundle / "logs" / filename
        if job["status"] == "completed":
            with _source(log).open("rb") as stream, dest.open("wb") as output:
                output.writelines(deque(stream, maxlen=200))
        else:
            shutil.copyfile(_source(log), dest)


def _report(card_name, card_sha256, code_tar_sha256, commands, state, missing):
    lines = ["# RAVD 服务器作业回传", "",
             f"- 交接卡文件名 `{card_name}`", f"- 交接卡 SHA256 `{card_sha256}`",
             f"- 代码包 SHA256 `{code_tar_sha256}`", f"- 累计 GPU 小时 `{state['gpu_hours']}`",
             "", "## 实际执行的命令", ""]
    for command in commands:
        lines.extend("    " + line for line in command.split("\n"))
        lines.append("")
    if not commands:
        lines.extend(["无", ""])
    lines.extend(["## 作业状态", "", "| 状态 | 作业数 |", "| --- | ---: |"])
    lines.extend(f"| {status} | {count} |" for status, count in status_counts(state).items())
    lines.extend(["", "## 缺失验证集预测", ""])
    lines.extend([f"- `{path}`" for path in missing] or ["无"])
    for heading in ("偏离卡片之处及理由", "代码修改清单", "未完成事项", "需要 Claude 或用户决定的问题"):
        lines.extend(["", f"## {heading}", "", _PLACEHOLDER])
    return "\n".join(lines) + "\n"


def _sum_line(digest, path):
    escaped = path.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "\\r")
    prefix = "\\" if path != escaped else ""
    return f"{prefix}{digest}  {escaped}"


def _write_sums(bundle, entries):
    lines = [_sum_line(digest, name) for name, digest in sorted(entries.items())]
    content = ("\n".join(lines) + "\n").encode("utf-8")
    with atomic_output(bundle / "SHA256SUMS") as stream:
        stream.write(content)


def build_return(queue_path, out_dir, *, card_name, card_sha256, code_tar_sha256, commands) -> Path:
    out = Path(out_dir).absolute()
    if out.is_symlink() or (out.exists() and (not out.is_dir() or any(out.iterdir()))):
        raise ValueError(f"out_dir must be absent or an empty directory: {out}")
    if not all(re.fullmatch(_DIGEST, value) for value in (card_sha256, code_tar_sha256)):
        raise ValueError("card_sha256 and code_tar_sha256 must be hexadecimal SHA256 digests")
    queue = load_queue(queue_path)
    ledger = _source(queue.directory / "jobs.json")
    raw = ledger.read_bytes()
    state = json.loads(raw)
    if state["queue_name"] != queue.queue_name or state["queue_sha256"] != queue.queue_sha256:
        raise ValueError("jobs.json does not identify this queue file")
    queue.check_jobs(state)
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as work:
        bundle = Path(work) / "bundle"
        for subdir in _DIRECTORIES:
            (bundle / subdir).mkdir(parents=True)
        (bundle / "jobs.json").write_bytes(raw)
        write_json(bundle / "env.json", collect_env())
        missing = []
        for job in state["jobs"]:
            _collect_job(queue, job, bundle, missing)
        report = _report(card_name, card_sha256, code_tar_sha256, commands, state, missing)
        (bundle / "REPORT.md").write_text(report, encoding="utf-8")
        entries = {path.relative_to(bundle).as_posix(): file_sha256(path)
                   for path in bundle.rglob("*") if path.is_file()}
        _write_sums(bundle, entries)
        latest = json.loads(ledger.read_bytes())
        if latest["jobs"] != state["jobs"] or latest["queue_sha256"] != state["queue_sha256"]:
            raise ValueError("queue or attempts changed while collecting the return package")
        bundle.replace(out)
    return out


def _parse_sum(line):
    match = re.fullmatch(r"(\\?)(" + _DIGEST + r")  (.+)", line)
    if match is None:
        raise ValueError("invalid SHA256SUMS line")
    escape, digest, name = match.groups()
    if escape:
        escapes = {"\\": "\\", "n": "\n", "r": "\r"}
        name = re.sub(r"\\(.)", lambda m: escapes[m[1]], name)
    rel = PurePosixPath(name)
    if (rel.is_absolute() or ".." in rel.parts or not rel.parts or rel.as_posix() != name
            or name == "SHA256SUMS" or "\0" in name or _sum_line(digest, name) != line):
        raise ValueError("invalid SHA256SUMS path")
    return name, digest.lower()


def _inspect_layout(root, *, flat_diffs=False):
    files, dirs = {}, set()
    unreadable, forbidden = set(), set()
    if root.is_symlink():
        forbidden.add(".")
    elif root.is_dir():
        directories = [root]
        while directories:
            directory = directories.pop()
            try:
                for path in directory.iterdir():
                    name = path.relative_to(root).as_posix()
                    if path.is_symlink():
                        forbidden.add(name)
                    elif path.is_dir():
                        dirs.add(name)
                        directories.append(path)
                        continue
                    elif not path.is_file() or _forbidden(path.name):
                        forbidden.add(name)
                    files[name] = path
            except OSError:
                unreadable.add(directory.relative_to(root).as_posix())
    missing = set(_FILES) - (files.keys() - forbidden)
    missing.update(set(_DIRECTORIES) - dirs)
    if flat_diffs:
        forbidden.update(name for name in dirs if name.startswith("diffs/"))
    return files, missing, unreadable, forbidden


def _check_return(root, *, for_reseal=False):
    files, missing, mismatched, forbidden = _inspect_layout(root, flat_diffs=for_reseal)
    manifest = "SHA256SUMS"
    entries = {}
    if manifest not in missing:
        try:
            with files[manifest].open("rb") as stream:
                for number, line in enumerate(stream, 1):
                    try:
                        name, digest = _parse_sum(line.removesuffix(b"\n").decode("utf-8"))
                        if name in entries:
                            raise ValueError(f"duplicate SHA256SUMS path {name!r}")
                        entries[name] = digest
                    except (ValueError, KeyError) as exc:
                        if for_reseal:
                            raise ValueError(f"invalid {manifest} line {number}: {exc}") from exc
                        mismatched.add(manifest)
        except OSError:
            mismatched.add(manifest)
    editable = set()
    if for_reseal:
        editable = {name for name in entries.keys() | files.keys()
                    if name == "REPORT.md" or name.startswith("diffs/")}
        for name in editable - files.keys():
            del entries[name]
    missing.update(entries.keys() - files.keys())
    extra = files.keys() - entries.keys() - {manifest} - editable
    for name in files.keys() - {manifest} - extra - forbidden:
        try:
            digest = file_sha256(files[name])
            if name in editable:
                entries[name] = digest
            elif digest != entries[name]:
                mismatched.add(name)
        except OSError:
            mismatched.add(name)
    result = {"ok": not (missing or mismatched or extra or forbidden), "missing": sorted(missing),
              "mismatched": sorted(mismatched), "extra": sorted(extra), "forbidden": sorted(forbidden)}
    return result, entries


def verify_return(out_dir) -> dict:
    result, _ = _check_return(Path(out_dir))
    return result


def _unfilled_sections(report):
    section = "REPORT.md"
    fence = ""
    pending = []
    for line in report.splitlines():
        delimiter = re.match(r" {0,3}(`{3,}|~{3,})(.*)", line)
        if delimiter:
            token, suffix = delimiter.groups()
            if not fence:
                fence = token
            elif token.startswith(fence) and not suffix.strip():
                fence = ""
        elif not fence:
            heading = re.fullmatch(r" {0,3}#{1,6}[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*", line)
            if heading:
                section = heading[1].strip() or "REPORT.md"
        if _PLACEHOLDER in line and section not in pending:
            pending.append(section)
    return pending


def reseal_return(out_dir) -> dict:
    """Reseal a filled report and its diffs against the existing checksums for all other files."""
    root = Path(out_dir)
    try:
        check, entries = _check_return(root, for_reseal=True)
        if not check["ok"]:
            raise ValueError(f"invalid return package: {json.dumps(check, ensure_ascii=False)}")
        pending = _unfilled_sections((root / "REPORT.md").read_text(encoding="utf-8"))
        if pending:
            raise ValueError(f"REPORT.md contains {_PLACEHOLDER} in: {', '.join(pending)}")
        _write_sums(root, entries)
        result = verify_return(root)
    except OSError as exc:
        raise ValueError(f"cannot reseal {root}: {exc}") from exc
    if not result["ok"]:
        raise ValueError(f"return verification failed: {json.dumps(result, ensure_ascii=False)}")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    build = sub.add_parser("build")
    for option in ("queue", "out", "card-name", "card-sha256", "code-tar-sha256"):
        build.add_argument("--" + option, required=True)
    build.add_argument("--command", action="append", default=[])
    for action in ("verify", "reseal"):
        sub.add_parser(action).add_argument("--dir", type=Path, required=True)
    argv = sys.argv[1:] if argv is None else argv
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        if exc.code == 2 and argv and argv[0] == "reseal":
            raise SystemExit(1) from None
        raise
    try:
        if args.action == "build":
            print(build_return(args.queue, args.out, card_name=args.card_name, card_sha256=args.card_sha256,
                               code_tar_sha256=args.code_tar_sha256, commands=args.command))
            return 0
        result = reseal_return(args.dir) if args.action == "reseal" else verify_return(args.dir)
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result["ok"] else 1
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
