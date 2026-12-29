"""Package tracked anonymous evidence from the linked paper repository."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import time
from zipfile import BadZipFile, ZipFile

if __package__:
    from . import paper_check
    from .make_supplement import Scanner, SupplementError, encoding, git, report_hits, write_zip
else:
    import paper_check
    from make_supplement import Scanner, SupplementError, encoding, git, report_hits, write_zip


def git_root(path):
    return Path(os.fsdecode(git(path, "rev-parse", "--show-toplevel")).rstrip("\n")).resolve()


def collect(source, allow_dirty):
    status = git(source, "status", "--porcelain=v1", "--no-renames", "-uno", "-z", "--", ".")
    if status:
        names = [os.fsdecode(item[3:]) for item in status.split(b"\0") if item]
        print("Uncommitted evidence files:", *names, sep="\n  ", file=sys.stderr)
        if not allow_dirty:
            raise SupplementError("commit the evidence or use --allow-dirty for working copies")

    files = {}
    for entry in git(source, "ls-files", "--stage", "-z", "--", ".").split(b"\0"):
        if not entry:
            continue
        header, raw = entry.split(b"\t", 1)
        mode, _, stage = header.split()
        name = os.fsdecode(raw)
        path = source / name
        if (stage != b"0" or not mode.startswith(b"100") or not name.isprintable()
                or "\\" in name or path.resolve() != path or not path.is_file()):
            raise SupplementError(f"expected a tracked regular file: evidence/{name!r}")
        files[f"evidence/{name}"] = path.read_bytes()
    if not files:
        raise SupplementError("no tracked evidence files")
    return files


def scan(files, terms):
    scanner = Scanner(paper_check.normalise_terms(terms))
    # Avoid restarting an unanchored mailbox search at every bit in correctness vectors.
    scanner.patterns = [(key, pattern) for key, pattern in scanner.patterns if key != "email"]
    scanner.patterns.extend([
        ("email", re.compile(r"(?<![\w.+-])" + paper_check.EMAIL_RE.pattern)),
        ("code-host", re.compile("|".join(map(re.escape, paper_check.CODE_HOSTS)), re.I)),
        ("internal-path", re.compile(r"outputs[/\\]+ravd", re.I)),
        ("CJK", re.compile(r"[\u3400-\u9fff\uf900-\ufaff\U00020000-\U000323af]")),
        ("server-path", re.compile(
            r"/(?:root|srv|mnt|scratch|data\d*|storage|cluster|work|workspace|shared|"
            r"opt|var|tmp|private|Volumes|usr|etc|nas|public|gpfs|lustre)/"
            r"|:/[^/]|@(?:[\w.-]+):|(?:ssh|sftp|file)://|(?<!\\)(\\\\?)\1[\w.-]+\1[\w.-]", re.I)),
        ("absolute-path", re.compile(
            r"(?<![\w./])(?:~/|[a-z]:[/\\]|/(?:[\w.~+-]+/)[\w.~+-]|/[\w-]+\.\w+)", re.I)),
    ])
    total = 0
    for name, data in files.items():
        try:
            text = data.decode(encoding(data))
        except UnicodeDecodeError as exc:
            raise SupplementError(f"{name}: cannot scan text at byte {exc.start}") from exc
        if "\0" in text:
            raise SupplementError(f"{name}: cannot scan binary content")
        path_hits = scanner.hits(name, path=True)
        hits = scanner.hits(text)
        report_hits(name, path_hits, hits, text)
        total += len(path_hits) + len(hits)
    print(f"Anonymity scan: {total} findings", flush=True)
    if total:
        raise SupplementError("anonymity findings prevent packaging")


def commands(readme):
    """Run each distinct shell example as a local Python script, without a shell."""
    result = []
    for _, block in re.findall(r"^(~~~|`{3})(?:sh|bash)\n(.*?)^\1$", readme, flags=re.M | re.S):
        for line in block.splitlines():
            if not line.strip():
                continue
            if not re.fullmatch(r"python3 [\w-]+\.py(?: --[\w-]+)*", line):
                raise SupplementError(f"unsupported README command: {line}")
            if line not in result:
                result.append(line)
    if not result:
        raise SupplementError("no reproduction commands in evidence/README.md")
    return result


# -S skips .pth files, including editable installs. Add only the environment's
# package directories and the extracted script directory for sibling imports.
RUN_SCRIPT = """
import os, runpy, sys
sys.path.insert(0, os.getcwd())
sys.path.extend(dict.fromkeys(sys.argv[1:3]))
del sys.argv[:3]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def check(archive, command, stage):
    # Writers and checks must see the original archive independently.
    with tempfile.TemporaryDirectory(dir=stage) as temp, ZipFile(archive) as bundle:
        work = Path(temp) / "evidence"
        bundle.extractall(temp)
        regenerate = command == "python3 generate_tables.py"
        if regenerate and (work / "tables").is_dir():
            shutil.rmtree(work / "tables")
        env = dict(HOME=temp, TMPDIR=temp, PATH=os.defpath, GIT_CEILING_DIRECTORIES=temp,
                   OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                   VECLIB_MAXIMUM_THREADS="1")
        packages = [sysconfig.get_path(key) for key in ("purelib", "platlib")]
        start = time.monotonic()
        proc = subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-c", RUN_SCRIPT, *packages, *command.split()[1:]],
            cwd=work, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
        )
        elapsed = time.monotonic() - start
        summary = f"{command} (exit {proc.returncode}, {elapsed:.2f}s)"
        if proc.returncode:
            return False, summary + "\n" + proc.stdout
        if regenerate:
            expected = {n for n in bundle.namelist() if n.startswith("evidence/tables/")}
            actual = {p.relative_to(temp).as_posix() for p in (work / "tables").rglob("*") if p.is_file()}
            changed = {n for n in expected & actual if bundle.read(n) != (Path(temp) / n).read_bytes()}
            differences = (expected ^ actual) | changed
            if differences or not expected:
                return False, summary + "\nTable mismatch: " + ", ".join(sorted(differences))
            summary += f" — {len(expected)} files in tables/ byte-identical"
        return True, summary


def verify(archive, roots):
    with ZipFile(archive) as bundle:
        jobs = commands(bundle.read("evidence/README.md").decode("utf-8").replace("\r\n", "\n"))
    base = Path(tempfile.gettempdir()).resolve()
    if any(base.is_relative_to(root) for root in roots):
        base = Path("/tmp").resolve()
    if any(base.is_relative_to(root) for root in roots):
        raise SupplementError("verification needs a temporary directory outside both repositories")
    with tempfile.TemporaryDirectory(dir=base, prefix="evidence-") as stage, \
            ThreadPoolExecutor(max_workers=3) as pool:
        pending = [pool.submit(check, archive, command, stage) for command in jobs]
        failed = 0
        for job in as_completed(pending):
            ok, summary = job.result()
            print(summary, flush=True)
            failed += not ok
        if failed:
            raise SupplementError(f"{failed} of {len(jobs)} verification commands failed")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-dirty", action="store_true", help="use tracked working copies with pending changes")
    parser.add_argument("--verify", action="store_true", help="run the extracted README commands before saving")
    parser.add_argument("--out", type=Path, default=Path("dist/evidence.zip"))
    args = parser.parse_args(argv)
    try:
        root = git_root(Path.cwd())
        source = (root / "paper").resolve() / "ijcai2027/evidence"
        paper = git_root(source)
        if paper == root or source.resolve() != source or not source.is_relative_to(paper):
            raise SupplementError("expected evidence in the linked paper repository")
        files = collect(source, args.allow_dirty)
        scan(files, paper_check.git_identity_terms(root) | paper_check.git_identity_terms(paper))
        out = args.out.absolute()
        if out.resolve().is_relative_to(source):
            raise SupplementError("ZIP destination must be outside evidence/")
        out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=out.parent, prefix=".evidence-") as temp:
            archive = Path(temp) / "bundle.zip"
            write_zip(archive, files)
            if args.verify:
                verify(archive, (root, paper))
            archive.replace(out)
        print(f"{out}: {out.stat().st_size} bytes, {len(files)} files")
    except (SupplementError, OSError, BadZipFile, UnicodeError, KeyError) as exc:
        print(f"make_evidence_package: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
