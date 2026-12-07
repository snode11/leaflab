"""Build an anonymous ZIP from tracked source files. Run from the repository root.

Report lines use the sanitized member name, source line (0 for paths), and rule.
Each matching rule is reported, including overlaps. Only archive copies are redacted.
The UTF-8 manifest lists the other members and their uncompressed byte sizes.
"""
import argparse
from bisect import bisect_right
import codecs
import fcntl
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
from typing import NamedTuple
import unicodedata
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

if __package__:
    from . import paper_check
else:
    import paper_check


WHITELIST = (
    "experiments/ravd", "analysis", "tests/ravd", "tests/analysis",
    "pyproject.toml", "requirements-dev.txt",
)
EXCLUDED_DIRS = {
    "outputs", "paper", "docs", "dist", "__pycache__", ".venv", ".pytest_cache",
    "checkpoint", "checkpoints", "ckpt", "ckpts",
}
DATA_DIRS = {"data", "dataset", "datasets"}
EXCLUDED_SUFFIXES = set("""
    .npz .npy .mat .csv .tsv .json .jsonl .ndjson .parquet .arrow .feather .h5 .hdf5
    .pkl .pickle .joblib .sqlite .sqlite3 .db .pt .pth .ckpt .safetensors .onnx
    .bin .dat .zip .tar .gz .bz2 .xz .7z .tgz .whl .pyc .pyo .so .dylib .dll
    .jpg .jpeg .png .gif .bmp .tif .tiff .webp .pdf .mp4 .wav
""".split())
# The suite uses both namespace packages and sibling test-module imports.
PYTEST_ARGS = ("-m", "pytest", "tests/ravd", "tests/analysis", "-q",
               "-o", "consider_namespace_packages=true", "-o", "pythonpath=tests/ravd")
README = f"""# Install and run the tests

Run these commands in the extracted directory with Python 3.11.

```sh
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt torch scipy
python {" ".join(PYTEST_ARGS)}
```
"""
GITHUB = re.compile(
    r"(?:https?://|ssh://(?:git@)?|git@)?(?:www\.)?github\.com[/:][\w-]+"
    r"(?:/[\w.%~+@/-]*)?", re.I,
)
# Quoted paths may contain spaces. Preserve the surrounding string delimiters.
HOME_PATH = re.compile(
    r"""(?<=")/(?:Users|home)/[^"\r\n]+(?=")|(?<=')/(?:Users|home)/[^'\r\n]+(?=')"""
    r"""|(?:/(?:Users|home)/)(?:\\ |[^\s'"\x60<>\[\]{}(),;\\])+""", re.I,
)
HOME_IN_NAME = re.compile(r"/(?:Users|home)/.+", re.I)
BINARY_CONTROL = re.compile(rb"[\x00-\x08\x0e-\x1f\x7f]")
PYTHON = Path(__file__).absolute().parents[1] / ".venv/bin/python"


class SupplementError(Exception):
    pass


def git(root, *args):
    result = subprocess.run(["git", "-C", root, *args], capture_output=True)
    if result.returncode:
        raise SupplementError(f"git {args[0]} failed (exit {result.returncode})")
    return result.stdout


def selected(name, includes):
    path = PurePosixPath(name.lower())
    return (
        any(name == item or name.startswith(item + "/") or item == "." for item in includes)
        and not any(part.startswith(".git") or part in EXCLUDED_DIRS for part in path.parts)
        and not (DATA_DIRS.intersection(path.parts[:-1]) and path.suffix != ".py")
        and path.suffix not in EXCLUDED_SUFFIXES
        and name not in {"README.md", "manifest.txt"}
    )


def encoding(data):
    # Keep BOMs and original byte order, including when re-encoding redacted text.
    for bom, codec in ((codecs.BOM_UTF32_LE, "utf-32-le"), (codecs.BOM_UTF32_BE, "utf-32-be"),
                       (codecs.BOM_UTF16_LE, "utf-16-le"), (codecs.BOM_UTF16_BE, "utf-16-be")):
        if data.startswith(bom):
            return codec
    return "utf-8"


def tracked_texts(root, source, includes):
    """Use index membership with current bytes, or tree membership with committed blobs."""
    head = source == "head"
    listing = git(root, "ls-tree", "-rz", "HEAD") if head else git(root, "ls-files", "--stage", "-z")
    for entry in listing.split(b"\0"):
        if not entry:
            continue
        header, raw_name = entry.split(b"\t", 1)
        name = os.fsdecode(raw_name)
        if not selected(name, includes):
            continue
        if "\\" in name or any(not char.isprintable() for char in name):
            raise SupplementError("unsupported control character, encoding or backslash in tracked path")
        mode, _, oid_or_stage = header.split()
        if head:
            if not mode.startswith(b"100"):
                continue
            data = git(root, "cat-file", "blob", oid_or_stage)
        else:
            if oid_or_stage != b"0":
                raise SupplementError("unmerged entries in the selected paths")
            path = root / name
            if mode == b"160000" or path.resolve() != path or not path.is_file():
                continue
            with path.open("rb") as stream:
                prefix = stream.read(8192)
                if encoding(prefix) == "utf-8" and BINARY_CONTROL.search(prefix):
                    continue
                data = prefix + stream.read()
        codec = encoding(data)
        if codec == "utf-8" and BINARY_CONTROL.search(data):
            continue
        if data.startswith(b"version https://git-lfs.github.com/spec/"):
            continue
        try:
            content = data.decode(codec)
        except UnicodeDecodeError:
            if PurePosixPath(name).suffix.lower() in {".py", ".md", ".txt", ".toml", ".sh"}:
                raise SupplementError("could not decode a selected text file") from None
            continue
        yield name, content, codec
    yield "README.md", README, "utf-8"


class Hit(NamedTuple):
    start: int
    end: int
    category: str


class Scanner:
    def __init__(self, terms):
        self.patterns = [("email", paper_check.EMAIL_RE), ("github", GITHUB)]
        # Also catch terms inside identifiers and filenames (e.g. underscore-separated names).
        spellings = (unicodedata.normalize(form, term) for term in terms for form in ("NFC", "NFD"))
        for term in {t.lower(): t for t in spellings}.values():
            pattern = r"\s+".join(re.escape(part) for part in term.split())
            self.patterns.append(("identity-term", re.compile(pattern, re.I)))

    def hits(self, text, *, path=False):
        patterns = [*self.patterns, ("absolute-path", HOME_IN_NAME if path else HOME_PATH)]
        return sorted(Hit(m.start(), m.end(), category)
                      for category, pattern in patterns for m in pattern.finditer(text))


def substitute(text, hits, *, path=False):
    """Replace the union of overlapping spans; retain all individual hits for the report."""
    pieces = []
    pos = i = 0
    while i < len(hits):
        start, end, category = hits[i]
        absolute = category == "absolute-path"
        i += 1
        while i < len(hits) and hits[i].start < end:
            end = max(end, hits[i].end)
            absolute |= hits[i].category == "absolute-path"
            i += 1
        pieces.append(text[pos:start])
        if path:
            pieces.append(re.sub(r"[^/]+", "anon", text[start:end]))
        else:
            pieces.append("/path/to/resource" if absolute else "anon")
        pos = end
    return "".join(pieces) + text[pos:]


def report_hits(label, path_hits, hits, content):
    for hit in path_hits:
        print(f"{label}:0:{hit.category}")
    if hits:
        line_ends = [m.end() for m in re.finditer(r"\r\n|[\n\r]", content)]
        for hit in hits:
            print(f"{label}:{1 + bisect_right(line_ends, hit.start)}:{hit.category}")


def collect(root, args, scanner):
    files = {}
    prefixes = {}
    total = 0
    collision = False
    includes = (*WHITELIST, *args.include)
    for index, (original, content, codec) in enumerate(tracked_texts(root, args.source, includes), 1):
        # A leading slash also exposes home-directory patterns at the archive root.
        path_text = "/" + original
        path_hits = scanner.hits(path_text, path=True)
        name = substitute(path_text, path_hits, path=True)[1:]
        label = f"[entry {index}]" if scanner.hits("/" + name, path=True) else name
        hits = scanner.hits(content)
        report_hits(label, path_hits, hits, content)
        total += len(path_hits) + len(hits)
        # Distinct directories must not merge on case-insensitive filesystems either.
        old_parts, new_parts = original.split("/"), name.split("/")
        for depth in range(1, len(old_parts) + 1):
            old = "/".join(old_parts[:depth])
            key = unicodedata.normalize("NFC", "/".join(new_parts[:depth])).casefold()
            if prefixes.setdefault(key, old) != old or key == "manifest.txt":
                collision = True
        files[name] = (substitute(content, hits) if args.redact else content).encode(codec)
    print(f"{'Redaction' if args.redact else 'Report'} findings: {total}")
    if total and not args.redact:
        raise SupplementError("anonymity findings prevent publication")
    if collision:
        raise SupplementError("archive path collision after anonymization")
    if "README.md" not in files:
        raise SupplementError("required README filename matches an identity rule")
    manifest = "".join(f"{name}\t{len(files[name])}\n" for name in sorted(files))
    files["manifest.txt"] = manifest.encode("utf-8")
    # Check the actual final names, README, manifest and payload, including newly joined text.
    remaining = 0
    for index, (name, data) in enumerate(files.items(), 1):
        content = data.decode(encoding(data))
        path_hits, hits = scanner.hits("/" + name, path=True), scanner.hits(content)
        report_hits(f"[entry {index}]" if path_hits else name, path_hits, hits, content)
        remaining += len(path_hits) + len(hits)
    print(f"Final anonymity scan: {remaining} findings")
    if remaining:
        raise SupplementError("final anonymity scan still has findings")
    return files


def write_zip(path, files):
    with ZipFile(path, "w") as archive:
        for name in sorted(files):
            info = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(info, files[name], compress_type=ZIP_DEFLATED)


def publish(archive, out, manifest_bytes):
    """Serialize writers sharing the sidecar and roll it back if ZIP replacement fails."""
    manifest = out.with_name("manifest.txt")
    staged = archive.with_name("manifest.txt")
    backup = archive.with_name("previous-manifest")
    staged.write_bytes(manifest_bytes)
    directory = os.open(out.parent, os.O_RDONLY)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX)
        if os.path.lexists(manifest):
            os.link(manifest, backup, follow_symlinks=False)
        staged.replace(manifest)
        try:
            archive.replace(out)
        except OSError:
            if os.path.lexists(backup):
                backup.replace(manifest)
            else:
                manifest.unlink()
            raise
    finally:
        os.close(directory)


def run_tests(archive, stage):
    unpacked = stage / "unpacked"
    with ZipFile(archive) as bundle:
        bundle.extractall(unpacked)
    env = os.environ.copy()
    for key in ("PYTHONPATH", "PYTEST_ADDOPTS", "PYTEST_PLUGINS", paper_check.TERMS_FILE_ENV):
        env.pop(key, None)
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
               TMPDIR=str(stage), MPLCONFIGDIR=str(stage / "mpl"), XDG_CACHE_HOME=str(stage / "cache"),
               GIT_CEILING_DIRECTORIES=str(stage))
    result = subprocess.run(
        [PYTHON, *PYTEST_ARGS, "-p", "no:cacheprovider", "--color=no"],
        cwd=unpacked, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, errors="replace",
    )
    # Pytest's terminal summary distinguishes collection/setup errors from failed tests.
    lines = result.stdout.splitlines()
    summary = next((line for line in reversed(lines) if re.search(r"\bin \d+(?:\.\d+)?s\b", line)), "")
    counts = {label: int(n) for n, label in
              re.findall(r"(\d+) (passed|failed|errors?|skipped)\b", summary)}
    if summary:
        print(f"pytest: {counts.get('passed', 0)} passed, {counts.get('failed', 0)} failed, "
              f"{counts.get('errors', counts.get('error', 0))} errors, {counts.get('skipped', 0)} skipped "
              f"(exit {result.returncode})")
    else:
        print(f"pytest: no test counts available (exit {result.returncode})")
    if result.returncode:
        # Keep machine-specific traceback paths out of the report.
        for line in lines:
            if line.startswith(("FAILED tests/", "ERROR tests/")):
                print(line.split(" - ", 1)[0])
        raise SupplementError(f"archive tests did not pass (candidate ZIP: {archive.stat().st_size} bytes)")


def relative_include(value):
    path = PurePosixPath(value)
    if not value or path.is_absolute() or ".." in path.parts or "\\" in value:
        raise argparse.ArgumentTypeError("expected a repository-relative file or directory")
    return str(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0], epilog=__doc__.split("\n\n")[1])
    parser.add_argument("--source", type=str.lower, choices=("worktree", "head"), default="worktree")
    parser.add_argument("--include", type=relative_include, action="append", default=[],
                        help="additional tracked file or directory (repeatable)")
    parser.add_argument("--out", type=Path, default=Path("dist/supplement.zip"))
    parser.add_argument("--term", action="append", default=[])
    parser.add_argument("--terms-file", type=Path, default=os.environ.get(paper_check.TERMS_FILE_ENV),
                        help=f"one identity term per line (default: ${paper_check.TERMS_FILE_ENV})")
    parser.add_argument("--redact", action="store_true", help="replace findings in archive copies")
    parser.add_argument("--run-tests", action="store_true", help="require extracted archive tests to pass")
    args = parser.parse_args(argv)
    try:
        root = Path(os.fsdecode(git(Path.cwd(), "rev-parse", "--show-toplevel")).rstrip("\n")).resolve()
        terms = paper_check.git_identity_terms(root) | set(args.term)
        if args.terms_file:
            terms |= paper_check.read_terms_file(args.terms_file)
        scanner = Scanner(paper_check.normalise_terms(terms))
        files = collect(root, args, scanner)
        out = args.out.absolute()
        if out.name.casefold() == "manifest.txt":
            raise SupplementError("ZIP and manifest need distinct destinations")
        out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=out.parent, prefix=".supplement-") as temp:
            stage = Path(temp)
            archive = stage / "bundle.zip"
            write_zip(archive, files)
            size = archive.stat().st_size
            if args.run_tests:
                run_tests(archive, stage)
            publish(archive, out, files["manifest.txt"])
        print(f"ZIP: {size} bytes, {len(files)} entries")
    except SupplementError as error:
        print(f"make_supplement: {error}", file=sys.stderr)
        return 1
    except (OSError, UnicodeError) as error:
        print(f"make_supplement: input/output error ({type(error).__name__})", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
