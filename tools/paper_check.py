"""Pre-submission checks for the IJCAI-27 paper in paper/ijcai2027.

By default, build main.tex and, when present, supplementary.tex with pdflatex
and bibtex or Tectonic in a temporary directory. A custom --main or an existing
--pdf selects just one document. Checks include:

* pages (main paper only): body pages (main content and appendices, up to the ``paper-check:body-end`` label
  in main.tex) against the 7-page limit, total pages against 7 + 2 reference pages, and
  figure or table captions that float past the end of the body;
* anonymity: identity terms (repository authors, the GitHub owner and repository name, and
  any ``--term`` or terms file entries), e-mail addresses, code-hosting links, non-anonymous
  ``\\author`` blocks, acknowledgements, ``\\thanks`` and first-person self-references, in the
  .tex sources and the PDF text, plus author, title, subject and keywords in the PDF metadata.
  Tracked paths, text and PDF Info/XMP are checked once for CJK, internal paths and identity
  terms (requires pypdf for tracked PDFs);
* unresolved items: ``\\inputsection`` files that do not exist yet, ``\\pending{}``
  placeholders, undefined citations and references in the LaTeX and BibTeX logs, and ``??``
  in the PDF text.

Use --strict --sync to copy the built PDFs into the paper directory only when
all checks pass. JSON keeps the main report at the top level and includes the
supplement report under "supplement" (null when absent).

Exit status: 0 on success, 1 for page or anonymity findings in any checked
document or unresolved items under --strict, 2 for build, read or sync errors.

Usage::

    python tools/paper_check.py --strict             # build and check both documents
    python tools/paper_check.py --strict --sync      # also copy PDFs to the paper directory
    python tools/paper_check.py --outdir /tmp/paper  # keep build outputs
    python tools/paper_check.py --pdf main.pdf --aux main.aux --log main.log  # no build
    python tools/paper_check.py --term "Some University" --terms-file ~/.paper_terms
"""
import argparse
import codecs
from contextlib import ExitStack
from dataclasses import asdict, dataclass, field
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PAPER_DIR = ROOT / "paper/ijcai2027"
BODY_PAGE_LIMIT = 7
REFERENCE_PAGE_LIMIT = 2
BODY_END_LABEL = "paper-check:body-end"
TERMS_FILE_ENV = "PAPER_CHECK_TERMS_FILE"
MIN_TERM_LENGTH = 4
MAX_LATEX_RUNS = 5

CODE_HOSTS = (
    "github.com", "github.io", "githubusercontent.com", "gitlab.com", "bitbucket.org",
    "huggingface.co", "drive.google.com", "dropbox.com", "gitee.com",
)
CODE_HOST_RE = re.compile(
    r"(?:https?://)?(?:[\w-]+\.)*(?:" + "|".join(re.escape(h) for h in CODE_HOSTS)
    + r")(?:/[^\s{}\\]*)?", re.IGNORECASE)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
SELF_REFERENCE_RE = re.compile(
    r"\b(?:our|my)\s+(?:previous|prior|earlier|own)\s+(?:work|paper|study|studies|method)\b"
    r"|\bwe\s+(?:previously|earlier)\s+(?:showed|shown|proposed|introduced|reported)\b",
    re.IGNORECASE)
TEX_IDENTITY_COMMANDS = (
    (re.compile(r"\\thanks\s*\{"), "\\thanks footnote"),
    (re.compile(r"\\affiliations\b"), "\\affiliations block"),
    (re.compile(r"\\emails\b"), "\\emails block"),
    (re.compile(r"\\(?:sub)*section\*?\s*\{\s*Acknowledg", re.IGNORECASE),
     "acknowledgements section"),
    (re.compile(r"\\(?:sub)*section\*?\s*\{\s*Contribution Statement", re.IGNORECASE),
     "contribution statement"),
)
INPUT_RE = re.compile(r"\\(input|include|inputsection)\s*\{([^}]+)\}")
AUTHOR_RE = re.compile(r"\\author\s*\{")
PENDING_RE = re.compile(r"\\pending\s*\{")
UNDEFINED_RE = re.compile(r"(Citation|Reference) `([^']+)' on page (\d+) undefined")
BIBTEX_MISSING_RE = re.compile(r"I didn't find a database entry for \"([^\"]+)\"")
RERUN_RE = re.compile(r"Rerun to get|re-run to get|Label\(s\) may have changed", re.IGNORECASE)
CAPTION_RE = re.compile(r"\b(Table|Figure|Algorithm)\s+(\d+):")
BOT_AUTHORS = {"claude", "github", "github actions", "dependabot", "dependabot[bot]"}


class CheckError(Exception):
    """The paper could not be built or read."""


@dataclass
class Finding:
    category: str
    where: str
    detail: str


@dataclass
class Report:
    pdf: str = ""
    total_pages: int = 0
    body_pages: int = 0
    body_end_source: str = ""
    references_page: int = 0
    page_findings: list = field(default_factory=list)
    anonymity: list = field(default_factory=list)
    missing_sections: list = field(default_factory=list)
    pending: list = field(default_factory=list)
    undefined: list = field(default_factory=list)
    question_marks: list = field(default_factory=list)
    overfull_boxes: int = 0

    def unresolved_count(self):
        return (len(self.missing_sections) + len(self.pending) + len(self.undefined)
                + len(self.question_marks))


# ---------------------------------------------------------------- TeX sources

def strip_comment(line):
    """Return the part of a TeX line before an unescaped %."""
    match = re.search(r"(?<!\\)(?:\\\\)*%", line)
    return line if match is None else line[:match.end() - 1]


def resolve_input(paper_dir, command, name):
    name = name.strip()
    if command == "inputsection":
        path = paper_dir / "sections" / f"{name}.tex"
    else:
        path = paper_dir / name
        if path.suffix != ".tex":
            path = path.with_name(path.name + ".tex")
    return path


def collect_tex_files(paper_dir, main_name="main.tex"):
    """Follow \\input, \\include and \\inputsection from main.tex.

    Returns (existing files in reading order, missing \\inputsection files).
    """
    paper_dir = Path(paper_dir)
    seen, ordered, missing = set(), [], []

    def visit(path):
        if path in seen:
            return
        seen.add(path)
        ordered.append(path)
        for line in path.read_text(encoding="utf-8").splitlines():
            for command, name in INPUT_RE.findall(strip_comment(line)):
                if "#" in name:  # macro definitions such as \input{sections/#1}
                    continue
                target = resolve_input(paper_dir, command, name)
                if target.is_file():
                    visit(target)
                elif command == "inputsection":
                    missing.append(str(target.relative_to(paper_dir)))

    visit(paper_dir / main_name)
    return ordered, missing


def balanced_argument(text, start):
    """Return (content, end) of the brace group whose { is at text[start]."""
    depth = 0
    for index in range(start, len(text)):
        char = text[index]
        if char == "\\":
            continue
        if char == "{" and (index == 0 or text[index - 1] != "\\"):
            depth += 1
        elif char == "}" and text[index - 1] != "\\":
            depth -= 1
            if depth == 0:
                return text[start + 1:index], index
    return text[start + 1:], len(text)


def uncommented_text(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    return "\n".join(strip_comment(line) for line in lines)


def line_of(text, offset):
    return text.count("\n", 0, offset) + 1


def find_pending(paths, paper_dir):
    found = []
    for path in paths:
        text = uncommented_text(path)
        for match in PENDING_RE.finditer(text):
            content, _ = balanced_argument(text, match.end() - 1)
            found.append(Finding("pending", f"{_rel(path, paper_dir)}:{line_of(text, match.start())}",
                                 " ".join(content.split())))
    return found


def check_tex_anonymity(paths, paper_dir, terms):
    findings = []
    term_patterns = [(term, _term_regex(term)) for term in terms]
    for path in paths:
        where = _rel(path, paper_dir)
        raw_lines = path.read_text(encoding="utf-8").splitlines()
        for number, raw in enumerate(raw_lines, 1):
            code = strip_comment(raw)
            for term, pattern in term_patterns:
                if pattern.search(raw):
                    scope = "" if pattern.search(code) else " (comment)"
                    findings.append(Finding("identity term", f"{where}:{number}{scope}", term))
            for match in CODE_HOST_RE.finditer(raw):
                scope = "" if match.start() < len(code) else " (comment)"
                findings.append(Finding("code-hosting link", f"{where}:{number}{scope}",
                                        match.group(0)))
            for match in EMAIL_RE.finditer(code):
                findings.append(Finding("e-mail address", f"{where}:{number}", match.group(0)))
            for pattern, label in TEX_IDENTITY_COMMANDS:
                if pattern.search(code):
                    findings.append(Finding("identity markup", f"{where}:{number}", label))
            match = SELF_REFERENCE_RE.search(code)
            if match:
                findings.append(Finding("first-person self-reference", f"{where}:{number}",
                                        match.group(0)))
        text = uncommented_text(path)
        for match in AUTHOR_RE.finditer(text):
            content, _ = balanced_argument(text, match.end() - 1)
            if " ".join(content.split()).lower() not in {"anonymous submission",
                                                          "anonymous", "anonymous authors"}:
                findings.append(Finding("non-anonymous \\author",
                                        f"{where}:{line_of(text, match.start())}",
                                        " ".join(content.split())[:80]))
    return findings


# ---------------------------------------------------------------- identity terms

def _term_regex(term):
    escaped = r"\s+".join(re.escape(part) for part in term.split())
    return re.compile(r"(?<![\w])" + escaped + r"(?![\w])", re.IGNORECASE)


def _git(repo, *args):
    try:
        result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                                text=True, timeout=30, check=False)
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout if result.returncode == 0 else ""


def terms_from_identity(name="", email=""):
    """Identity strings for one git author: full name, e-mail, login and mailbox name."""
    terms = set()
    name = " ".join(name.split())
    if name and name.lower() not in BOT_AUTHORS:
        terms.add(name)
    email = email.strip().lower()
    if email and not email.startswith("noreply@"):
        local, _, domain = email.partition("@")
        if domain.endswith("users.noreply.github.com"):
            terms.add(local.split("+")[-1])
        elif domain:
            terms.add(email)
            terms.add(local)
    return terms


def terms_from_remote(url):
    """GitHub owner and repository name from a remote URL."""
    match = re.search(r"github\.com[:/]+([^/\s]+)/([^/\s]+?)(?:\.git)?/?$", url.strip())
    return set(match.groups()) if match else set()


def git_identity_terms(repo):
    terms = set()
    log = _git(repo, "log", "--format=%an%x00%ae%x00%cn%x00%ce")
    for line in log.splitlines():
        parts = line.split("\x00")
        for name, email in zip(parts[0::2], parts[1::2]):
            terms |= terms_from_identity(name, email)
    terms |= terms_from_identity(_git(repo, "config", "user.name").strip(),
                                 _git(repo, "config", "user.email").strip())
    for remote in _git(repo, "remote").split():
        terms |= terms_from_remote(_git(repo, "remote", "get-url", remote))
    return terms


def read_terms_file(path):
    lines = Path(path).expanduser().read_text(encoding="utf-8").splitlines()
    return {line.strip() for line in lines if line.strip() and not line.startswith("#")}


def normalise_terms(terms):
    clean = {" ".join(term.split()) for term in terms}
    return sorted(term for term in clean if len(term) >= MIN_TERM_LENGTH)


# ---------------------------------------------------------------- build

def _run_tex(command, cwd, env=None, timeout=300):
    try:
        result = subprocess.run(command, cwd=cwd, env=env, timeout=timeout, check=False,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                encoding="utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired) as error:
        raise CheckError(f"cannot run {command[0]}: {error}") from error
    if result.returncode:
        # Tectonic prints the source diagnostic before its engine failure summary.
        output = result.stdout.strip()
        error = re.search(r"^(?:error: |! |[^:\n]+:\d+: )", output, re.MULTILINE)
        detail = output[error.start():error.start() + 1500] if error else output[-1500:]
        raise CheckError(f"{command[0]} exited with {result.returncode}: {detail}")


def _build_tex_live(paper_dir, main_name, outdir):
    stem = Path(main_name).stem
    latex = ["pdflatex", "-interaction=nonstopmode", "-file-line-error",
             f"-output-directory={outdir}", main_name]
    env = dict(os.environ,
               BIBINPUTS=f"{paper_dir}{os.pathsep}{os.environ.get('BIBINPUTS', '')}",
               BSTINPUTS=f"{paper_dir}{os.pathsep}{os.environ.get('BSTINPUTS', '')}")

    def run_latex():
        _run_tex(latex, paper_dir, env)
        log_path = outdir / f"{stem}.log"
        if not log_path.is_file():
            raise CheckError("pdflatex produced no log")
        return log_path.read_text(encoding="latin-1")

    run_latex()
    aux = outdir / f"{stem}.aux"
    if aux.is_file() and "\\bibdata" in aux.read_text(encoding="latin-1"):
        _run_tex(["bibtex", stem], outdir, env, timeout=120)
        run_latex()
    for _ in range(MAX_LATEX_RUNS - 2):
        log = run_latex()
        if not RERUN_RE.search(log):
            break


def build(paper_dir, main_name, outdir):
    """Return PDF, aux, log and blg paths. Only bibliography builds produce a blg."""
    tex_live = shutil.which("pdflatex") and shutil.which("bibtex")
    if not tex_live and not shutil.which("tectonic"):
        raise CheckError("need both pdflatex and bibtex, or tectonic, "
                         "or pass --pdf/--aux/--log/--blg")
    paper_dir, outdir = Path(paper_dir).resolve(), Path(outdir).resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    stem = Path(main_name).stem
    pdf, aux, log, blg = (outdir / f"{stem}.{ext}" for ext in ("pdf", "aux", "log", "blg"))
    # Require fresh outputs even when the caller reuses a build directory.
    with tempfile.TemporaryDirectory(dir=outdir) as tmp:
        work = Path(tmp)
        if tex_live:
            _build_tex_live(paper_dir, main_name, work)
        else:
            _run_tex(["tectonic", "--only-cached", "--keep-logs", "--keep-intermediates",
                      "--outdir", str(work), main_name], paper_dir)
        for path in (pdf, aux, log):
            if not (work / path.name).is_file():
                raise CheckError(f"build produced no {path.name}")
        if not (work / blg.name).is_file():
            if "\\bibdata" in (work / aux.name).read_text(encoding="latin-1"):
                raise CheckError(f"build produced no {blg.name}")
            blg.unlink(missing_ok=True)
        for path in work.iterdir():
            if path.is_file():
                path.replace(outdir / path.name)
    return pdf, aux, log, blg


# ---------------------------------------------------------------- PDF

def pdf_pages_text(pdf):
    """Text of each page, in order."""
    if shutil.which("pdftotext"):
        result = subprocess.run(["pdftotext", "-enc", "UTF-8", str(pdf), "-"],
                                capture_output=True, timeout=120, check=False)
        if result.returncode == 0:
            pages = result.stdout.decode("utf-8", "replace").split("\f")
            return pages[:-1] if pages and not pages[-1].strip() else pages
    try:
        from pypdf import PdfReader
    except ImportError as error:
        raise CheckError("reading the PDF needs pdftotext (poppler) or pypdf") from error
    return [page.extract_text() or "" for page in PdfReader(str(pdf)).pages]


def pdf_metadata(pdf):
    if shutil.which("pdfinfo"):
        result = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, timeout=60,
                                check=False)
        if result.returncode == 0:
            info = {}
            for line in result.stdout.decode("utf-8", "replace").splitlines():
                key, sep, value = line.partition(":")
                if sep:
                    info[key.strip()] = value.strip()
            return info
    try:
        from pypdf import PdfReader
    except ImportError:
        return {}
    meta = PdfReader(str(pdf)).metadata or {}
    return {str(k).lstrip("/"): str(v) for k, v in meta.items()}


def pdf_metadata_fields(path):
    """Decode all Info entries and the document XMP packet, including XML entities."""
    try:
        from pypdf import PdfReader
    except ImportError as error:
        raise CheckError("scanning tracked PDF Info and XMP requires pypdf") from error
    try:
        reader = PdfReader(path)
        for key, value in (reader.metadata or {}).items():
            yield f"Info{key}", str(value.get_object())
        root = reader.trailer["/Root"]
        if "/Metadata" in root:
            data = root["/Metadata"].get_data()
            encoding = "utf-8-sig"
            if data.startswith((codecs.BOM_UTF32_BE, codecs.BOM_UTF32_LE)):
                encoding = "utf-32"
            elif data.startswith((codecs.BOM_UTF16_BE, codecs.BOM_UTF16_LE)):
                encoding = "utf-16"
            yield "XMP", html.unescape(data.decode(encoding))
    except Exception as error:
        raise CheckError(f"cannot scan metadata in {path}: {error}") from error


def check_tracked_anonymity(paper_dir, terms):
    """Check working copies of indexed files, including unused assets and TeX comments."""
    paper_dir = Path(paper_dir).resolve()
    try:
        paths = subprocess.run(["git", "ls-files", "-z", "--", "."], cwd=paper_dir,
                               check=True, capture_output=True).stdout.split(b"\0")
    except subprocess.CalledProcessError as error:
        if b"not a git repository" in error.stderr:
            return []  # Standalone TeX builds have no index.
        raise CheckError(f"cannot list tracked files: {error.stderr!r}") from error
    except OSError as error:
        raise CheckError(f"cannot list tracked files: {error}") from error

    patterns = [
        ("CJK", re.compile(r"[\u4e00-\u9fff]+")),
        ("internal path", re.compile(r"outputs/ravd|/Users/")),
        *(("identity term", re.compile(re.escape(term), re.IGNORECASE) if len(term) >= MIN_TERM_LENGTH
           else _term_regex(term)) for term in sorted(terms)),
    ]
    findings = []

    def scan(location, text):
        for category, pattern in patterns:
            for match in pattern.finditer(text):
                line = line_of(text, match.start())
                column = match.start() - text.rfind("\n", 0, match.start())
                findings.append(Finding(category, f"{location}:{line}:{column}", match[0][:80]))

    for raw in filter(None, paths):
        name = os.fsdecode(raw)
        path = paper_dir / name
        scan("path " + name, name)
        if not path.exists():
            continue
        if path.suffix.lower() == ".pdf":
            for field, value in pdf_metadata_fields(path):
                scan(f"{name} {field}", value)
        else:
            try:
                data = path.read_bytes()
                if data.startswith((codecs.BOM_UTF16_BE, codecs.BOM_UTF16_LE)):
                    scan(name, data.decode("utf-16"))
                elif b"\0" not in data:
                    scan(name, data.decode("utf-8-sig"))
            except (OSError, UnicodeError) as error:
                raise CheckError(f"cannot scan {name}: {error}") from error
    return findings


def check_pdf_metadata(info):
    findings = []
    for key in ("Author", "Title", "Subject", "Keywords"):
        value = info.get(key, "").strip()
        if value and value.lower() not in {"anonymous", "anonymous submission"}:
            findings.append(Finding("PDF metadata", key, value[:80]))
    return findings


def check_pdf_anonymity(pages, terms):
    findings = []
    term_patterns = [(term, _term_regex(term)) for term in terms]
    for number, text in enumerate(pages, 1):
        flat = " ".join(text.split())
        where = f"PDF page {number}"
        for term, pattern in term_patterns:
            if pattern.search(flat):
                findings.append(Finding("identity term", where, term))
        for match in CODE_HOST_RE.finditer(flat):
            findings.append(Finding("code-hosting link", where, match.group(0)))
        for match in EMAIL_RE.finditer(flat):
            findings.append(Finding("e-mail address", where, match.group(0)))
        match = SELF_REFERENCE_RE.search(flat)
        if match:
            findings.append(Finding("first-person self-reference", where, match.group(0)))
    return findings


def find_question_marks(pages):
    found = []
    for number, text in enumerate(pages, 1):
        flat = " ".join(text.split())
        for match in re.finditer(r"\?\?", flat):
            context = flat[max(0, match.start() - 30):match.end() + 30]
            found.append(Finding("??", f"PDF page {number}", context))
    return found


def references_page(pages):
    for number, text in enumerate(pages, 1):
        # PDF text extraction can join the margin line number to the heading.
        if any(re.fullmatch(r"References(?:\s*\d+)?", line.strip()) for line in text.splitlines()):
            return number
    return 0


# ---------------------------------------------------------------- logs

def body_end_page(aux_text, label=BODY_END_LABEL):
    match = re.search(r"\\newlabel\{" + re.escape(label) + r"\}\{\{[^}]*\}\{(\d+)\}", aux_text)
    return int(match.group(1)) if match else 0


def find_undefined(log_text, blg_text=""):
    found, seen = [], set()
    for kind, key, page in UNDEFINED_RE.findall(log_text):
        if (kind, key) not in seen:
            seen.add((kind, key))
            found.append(Finding(f"undefined {kind.lower()}", f"PDF page {page}", key))
    for key in BIBTEX_MISSING_RE.findall(blg_text):
        if ("bib", key) not in seen:
            seen.add(("bib", key))
            found.append(Finding("missing bib entry", "refs.bib", key))
    return found


def count_overfull(log_text):
    widths = re.findall(r"Overfull \\hbox \(([\d.]+)pt too wide\)", log_text)
    return sum(1 for width in widths if float(width) > 1.0)


# ---------------------------------------------------------------- pages

def check_pages(pages, body_end, body_limit, ref_limit):
    findings = []
    total = len(pages)
    if body_end > body_limit:
        findings.append(Finding("page limit", "body",
                                f"{body_end} body pages exceed the {body_limit}-page limit"))
    if total > body_limit + ref_limit:
        findings.append(Finding("page limit", "total",
                                f"{total} pages exceed {body_limit} + {ref_limit}"))
    for number in range(body_end + 1, total + 1):
        for kind, index in CAPTION_RE.findall(pages[number - 1]):
            findings.append(Finding("float after body", f"PDF page {number}",
                                    f"{kind} {index} is placed after the body"))
    return findings


# ---------------------------------------------------------------- driver

def run_checks(paper_dir, main_name, pdf, aux, log, blg, terms,
               body_limit=BODY_PAGE_LIMIT, ref_limit=REFERENCE_PAGE_LIMIT, *, supplement=False):
    paper_dir = Path(paper_dir)
    report = Report(pdf=str(pdf))
    tex_files, report.missing_sections = collect_tex_files(paper_dir, main_name)
    report.pending = find_pending(tex_files, paper_dir)

    pages = pdf_pages_text(pdf)
    report.total_pages = len(pages)
    if not supplement:
        report.references_page = references_page(pages)
        aux_text = Path(aux).read_text(encoding="latin-1") if aux and Path(aux).is_file() else ""
        report.body_pages = body_end_page(aux_text)
        report.body_end_source = f"label {BODY_END_LABEL}"
        if not report.body_pages:
            report.body_pages = report.references_page or report.total_pages
            report.body_end_source = ("References heading" if report.references_page
                                      else "last page")
        report.page_findings = check_pages(pages, report.body_pages, body_limit, ref_limit)

    log_text = Path(log).read_text(encoding="latin-1") if log and Path(log).is_file() else ""
    blg_text = Path(blg).read_text(encoding="latin-1") if blg and Path(blg).is_file() else ""

    report.anonymity = (check_tex_anonymity(tex_files, paper_dir, terms)
                        + check_pdf_anonymity(pages, terms)
                        + check_pdf_metadata(pdf_metadata(pdf)))
    report.undefined = find_undefined(log_text, blg_text)
    report.question_marks = find_question_marks(pages)
    report.overfull_boxes = count_overfull(log_text)
    return report


def _rel(path, base):
    try:
        return str(Path(path).resolve().relative_to(Path(base).resolve()))
    except ValueError:
        return str(path)


def format_report(report, body_limit=BODY_PAGE_LIMIT, ref_limit=REFERENCE_PAGE_LIMIT):
    out = [f"PDF: {report.pdf}"]
    sections = []
    if report.body_end_source:
        after = report.total_pages - report.body_pages
        out.append(f"Pages: body {report.body_pages}/{body_limit} (end from {report.body_end_source}), "
                   f"after body {after}/{ref_limit}, total {report.total_pages}; "
                   f"References heading on page {report.references_page or 'none'}")
        sections.append(("Page limit", report.page_findings))
    else:
        out.append(f"Pages: total {report.total_pages}")
    sections.extend([
        ("Anonymity", report.anonymity),
        ("Missing sections", [Finding("missing section", path, "skipped by \\IfFileExists")
                              for path in report.missing_sections]),
        ("Pending placeholders", report.pending),
        ("Undefined citations and references", report.undefined),
        ("?? in PDF", report.question_marks),
    ])
    for title, items in sections:
        out.append(f"{title}: {'OK' if not items else len(items)}")
        for item in items:
            out.append(f"  - [{item.category}] {item.where}: {item.detail}")
    out.append(f"Overfull hboxes (>1pt): {report.overfull_boxes}")
    return "\n".join(out)


def exit_status(report, strict=False):
    if report.page_findings or report.anonymity:
        return 1
    if strict and report.unresolved_count():
        return 1
    return 0


def sync_pdfs(paper_dir, reports):
    """Stage all copies before replacing any PDF and roll back a failed replacement."""
    with tempfile.TemporaryDirectory(dir=paper_dir, prefix=".paper-sync-") as tmp:
        stage = Path(tmp)
        destinations = []
        for report in reports:
            source = Path(report.pdf)
            shutil.copyfile(source, stage / source.name)
            destinations.append(paper_dir / source.name)

        replaced = []
        try:
            for dest in destinations:
                backup = stage / (dest.name + ".bak")
                if dest.exists() or dest.is_symlink():
                    os.link(dest, backup, follow_symlinks=False)
                (stage / dest.name).replace(dest)
                replaced.append((dest, backup))
        except OSError:
            for dest, backup in reversed(replaced):
                if backup.exists() or backup.is_symlink():
                    backup.replace(dest)
                else:
                    dest.unlink()
            raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--paper-dir", type=Path, default=DEFAULT_PAPER_DIR)
    parser.add_argument("--main", default="main.tex")
    parser.add_argument("--outdir", type=Path, help="build directory (default: temporary)")
    parser.add_argument("--pdf", type=Path, help="check this PDF instead of building")
    parser.add_argument("--aux", type=Path, help="aux file of --pdf (for the body-end label)")
    parser.add_argument("--log", type=Path, help="LaTeX log of --pdf")
    parser.add_argument("--blg", type=Path, help="BibTeX log of --pdf")
    parser.add_argument("--term", action="append", default=[],
                        help="extra identity term (name, affiliation, ...); repeatable")
    parser.add_argument("--terms-file", type=Path, default=os.environ.get(TERMS_FILE_ENV),
                        help=f"file with one identity term per line (default: ${TERMS_FILE_ENV})")
    parser.add_argument("--no-git-terms", action="store_true",
                        help="do not take identity terms from git authors and remotes")
    parser.add_argument("--body-limit", type=int, default=BODY_PAGE_LIMIT)
    parser.add_argument("--ref-limit", type=int, default=REFERENCE_PAGE_LIMIT)
    parser.add_argument("--strict", action="store_true",
                        help="also fail on missing sections, placeholders, undefined references or citations and ??")
    parser.add_argument("--sync", action="store_true",
                        help="copy PDFs to the paper directory after all strict checks pass")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    args = parser.parse_args(argv)
    if args.sync:
        if not args.strict or args.pdf or args.main != "main.tex":
            parser.error("--sync requires --strict, the default main.tex and no --pdf")
        if (args.outdir and args.outdir.is_dir() and args.paper_dir.is_dir()
                and args.outdir.samefile(args.paper_dir)):
            parser.error("--sync requires a build directory separate from the paper directory")

    terms = set(args.term)
    if args.terms_file:
        terms |= read_terms_file(args.terms_file)
    if not args.no_git_terms:
        terms |= git_identity_terms(args.paper_dir)
    tracked_terms = {term.strip() for term in terms if term.strip()}
    if not args.no_git_terms:
        for entry in _git(args.paper_dir, "log", "--format=%an%x00%ae").splitlines():
            tracked_terms.update(filter(None, entry.split("\x00")))
    terms = normalise_terms(terms)

    supplement = None
    try:
        with ExitStack() as stack:
            if args.pdf:
                if not args.pdf.is_file():
                    raise CheckError(f"{args.pdf} does not exist")
                files = args.pdf, args.aux, args.log, args.blg
            else:
                outdir = args.outdir or Path(stack.enter_context(
                    tempfile.TemporaryDirectory(prefix="paper-check-")))
                files = build(args.paper_dir, args.main, outdir)
            report = run_checks(args.paper_dir, args.main, *files, terms,
                                args.body_limit, args.ref_limit)
            reports = [report]
            supplement_tex = args.paper_dir / "supplementary.tex"
            if not args.pdf and args.main == "main.tex" and supplement_tex.is_file():
                files = build(args.paper_dir, supplement_tex.name, outdir)
                supplement = run_checks(args.paper_dir, supplement_tex.name, *files, terms,
                                        supplement=True)
                reports.append(supplement)

            report.anonymity.extend(check_tracked_anonymity(args.paper_dir, tracked_terms))
            status = max(exit_status(item, args.strict) for item in reports)
            if args.sync and status == 0:
                sync_pdfs(args.paper_dir, reports)
            if not args.pdf and not args.outdir:
                for item in reports:
                    item.pdf = "(temporary build)"
    except (CheckError, OSError) as error:
        print(f"paper_check: {error}", file=sys.stderr)
        return 2

    if args.json:
        data = asdict(report)
        data["supplement"] = asdict(supplement) if supplement else None
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        if supplement:
            print("Main paper (main.tex)")
        print(format_report(report, args.body_limit, args.ref_limit))
        if supplement:
            print("\nSupplementary material (supplementary.tex)")
            print(format_report(supplement))
    return status


if __name__ == "__main__":
    sys.exit(main())
