"""Paper checks on synthetic inputs and builds with TeX Live or Tectonic."""
import importlib.util
from pathlib import Path
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools/paper_check.py"
PAPER = ROOT / "paper/ijcai2027"
HAS_TEX = bool(shutil.which("tectonic") or (shutil.which("pdflatex") and shutil.which("bibtex")))
HAS_PDF_READER = bool(shutil.which("pdftotext") or importlib.util.find_spec("pypdf"))
HAS_TEMPLATE = (PAPER / "ijcai27.sty").is_file() and (PAPER / "named.bst").is_file()
requires_paper_build = pytest.mark.skipif(
    not (HAS_TEX and HAS_PDF_READER and HAS_TEMPLATE),
    reason="needs the IJCAI template, TeX Live or Tectonic, and a PDF reader")


@pytest.fixture(scope="module")
def check():
    spec = importlib.util.spec_from_file_location("paper_check_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


# ---------------------------------------------------------------- TeX sources

def test_strip_comment_keeps_escaped_percent(check):
    assert check.strip_comment(r"50\% of crops % note") == r"50\% of crops "
    assert check.strip_comment("% whole line") == ""
    assert check.strip_comment(r"a \\% b") == r"a \\"


def test_collect_follows_inputs_and_reports_missing_sections(check, tmp_path):
    write(tmp_path / "main.tex", "\n".join([
        r"\newcommand{\inputsection}[1]{\IfFileExists{sections/#1.tex}{\input{sections/#1}}{}}",
        r"\inputsection{intro}",
        r"\inputsection{method}",
        r"% \inputsection{ghost}",
        r"\input{extra}",
    ]))
    write(tmp_path / "sections/method.tex", r"\input{tables/t1}")
    write(tmp_path / "tables/t1.tex", "table")
    write(tmp_path / "extra.tex", "x")
    files, missing = check.collect_tex_files(tmp_path)
    names = [str(path.relative_to(tmp_path)) for path in files]
    assert names == ["main.tex", "sections/method.tex", "tables/t1.tex", "extra.tex"]
    assert missing == ["sections/intro.tex"]


def test_pending_spans_lines_and_nested_braces(check, tmp_path):
    path = write(tmp_path / "a.tex", "\n".join([
        r"\newcommand{\pending}[1]{\textcolor{red}{#1}}",
        r"Text \pending{first} and \pending{a {nested} value",
        r"over two lines}.",
        r"% \pending{commented out}",
    ]))
    found = check.find_pending([path], tmp_path)
    assert [(item.where, item.detail) for item in found] == [
        ("a.tex:2", "first"), ("a.tex:2", "a {nested} value over two lines")]


def test_clean_tex_has_no_anonymity_findings(check, tmp_path):
    path = write(tmp_path / "main.tex", "\n".join([
        r"\author{Anonymous Submission}",
        r"Prior work~\cite{x} uses crops; see \url{https://ijcai.org/}.",
    ]))
    assert check.check_tex_anonymity([path], tmp_path, ["Jane Roe"]) == []


def test_tex_leaks_are_reported(check, tmp_path):
    path = write(tmp_path / "main.tex", "\n".join([
        r"\author{Jane Roe \affiliations Example University \emails jane@example.edu}",
        r"Code: \url{https://github.com/jroe/project}.",
        r"In our previous work we used crops.",
        r"\section*{Acknowledgments}",
        r"% draft by Jane   Roe",
        r"Thanks\thanks{Funded.}",
    ]))
    found = check.check_tex_anonymity([path], tmp_path, ["Jane Roe", "Example University"])
    kinds = {(item.category, item.where) for item in found}
    assert ("identity term", "main.tex:1") in kinds
    assert ("identity term", "main.tex:5 (comment)") in kinds
    assert ("identity markup", "main.tex:1") in kinds
    assert ("e-mail address", "main.tex:1") in kinds
    assert ("code-hosting link", "main.tex:2") in kinds
    assert ("first-person self-reference", "main.tex:3") in kinds
    assert ("identity markup", "main.tex:4") in kinds
    assert ("identity markup", "main.tex:6") in kinds
    assert ("non-anonymous \\author", "main.tex:1") in kinds


def test_identity_term_matches_whole_words_only(check):
    pattern = check._term_regex("Roe")
    assert pattern.search("by J. Roe et al.")
    assert not pattern.search("Monroe")


# ---------------------------------------------------------------- identity terms

def test_terms_from_git_identity(check):
    assert check.terms_from_identity("Jane Roe", "jane@example.edu") == {
        "Jane Roe", "jane@example.edu", "jane"}
    assert check.terms_from_identity("jroe", "123+jroe@users.noreply.github.com") == {"jroe"}
    assert check.terms_from_identity("Claude", "noreply@anthropic.com") == set()


def test_terms_from_remote(check):
    assert check.terms_from_remote("https://github.com/jroe/project") == {"jroe", "project"}
    assert check.terms_from_remote("git@github.com:jroe/project.git") == {"jroe", "project"}
    assert check.terms_from_remote("/srv/mirror.git") == set()


def test_normalise_terms_drops_short_terms(check):
    assert check.normalise_terms({"Jane  Roe", "abc", "jroe"}) == ["Jane Roe", "jroe"]


def test_tracked_identity_in_unused_review(check, tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    paper = tmp_path / "paper/ijcai2027"
    write(paper / "reviews/internal.md", "By Jane Roe\n")
    assert check.check_tracked_anonymity(paper, ["Jane Roe"]) == []
    subprocess.run(["git", "add", "-f", "--", "reviews/internal.md"], cwd=paper, check=True)
    assert check.check_tracked_anonymity(paper, ["Jane Roe"]) == [
        check.Finding("identity term", "reviews/internal.md:1:4", "Jane Roe")]


# ---------------------------------------------------------------- logs and pages

def test_body_end_page_from_aux(check):
    aux = r"\newlabel{paper-check:body-end}{{3}{7}{Results}{section*.20}{}}"
    assert check.body_end_page(aux) == 7
    assert check.body_end_page(r"\newlabel{other}{{1}{2}}") == 0


def test_undefined_references_and_bib_entries(check):
    log = "\n".join([
        "LaTeX Warning: Citation `smith2020' on page 2 undefined on input line 5.",
        "LaTeX Warning: Reference `tab:x' on page 3 undefined on input line 9.",
        "LaTeX Warning: Citation `smith2020' on page 4 undefined on input line 12.",
    ])
    blg = 'Warning--I didn\'t find a database entry for "smith2020"'
    found = check.find_undefined(log, blg)
    assert [(item.category, item.detail) for item in found] == [
        ("undefined citation", "smith2020"), ("undefined reference", "tab:x"),
        ("missing bib entry", "smith2020")]


def test_overfull_boxes_ignore_tiny_overflows(check):
    log = "Overfull \\hbox (0.5pt too wide)\nOverfull \\hbox (12.3pt too wide)\n"
    assert check.count_overfull(log) == 1


def test_page_limits(check):
    pages = ["body"] * 7 + ["References"] * 2
    assert check.check_pages(pages, 7, 7, 2) == []
    long_body = ["body"] * 8 + ["References"]
    assert [item.where for item in check.check_pages(long_body, 8, 7, 2)] == ["body"]
    too_many = ["body"] * 6 + ["References"] * 4
    assert [item.where for item in check.check_pages(too_many, 6, 7, 2)] == ["total"]
    late_float = ["body"] * 6 + ["References\nTable 3: Late table."]
    found = check.check_pages(late_float, 6, 7, 2)
    assert [(item.category, item.where) for item in found] == [
        ("float after body", "PDF page 7")]


def test_pdf_text_checks(check):
    pages = ["Intro by Jane\nRoe.\nSee Table ??.", "References\njroe@example.edu"]
    assert check.references_page(pages) == 2
    found = check.check_pdf_anonymity(pages, ["Jane Roe"])
    assert {(item.category, item.where) for item in found} == {
        ("identity term", "PDF page 1"), ("e-mail address", "PDF page 2")}
    marks = check.find_question_marks(pages)
    assert [item.where for item in marks] == ["PDF page 1"]


def test_pdf_metadata(check):
    assert check.check_pdf_metadata({"Author": "", "Title": "", "Creator": "LaTeX"}) == []
    found = check.check_pdf_metadata({"Author": "Jane Roe", "Title": "Paper"})
    assert [item.where for item in found] == ["Author", "Title"]


def test_exit_status(check):
    report = check.Report()
    assert check.exit_status(report) == 0
    report.pending = [check.Finding("pending", "a.tex:1", "x")]
    assert check.exit_status(report) == 0
    assert check.exit_status(report, strict=True) == 1
    report.anonymity = [check.Finding("identity term", "PDF page 1", "x")]
    assert check.exit_status(report) == 1


# ---------------------------------------------------------------- builds

SYNTHETIC_MAIN = r"""\documentclass{article}
\pdfpagewidth=8.5in
\pdfpageheight=11in
\usepackage{ijcai27}
\usepackage{times}
\usepackage[hidelinks]{hyperref}
\usepackage{xcolor}
\newcommand{\pending}[1]{\textcolor{red}{[Pending: #1]}}
\newcommand{\inputsection}[1]{\IfFileExists{sections/#1.tex}{\input{sections/#1}}{}}
\title{Synthetic}
\author{Anonymous Submission}
\begin{document}
\maketitle
\inputsection{intro}
\inputsection{body}
\label{paper-check:body-end}
\bibliographystyle{named}
\bibliography{refs}
\end{document}
"""


def synthetic_paper(root, paragraphs, extra=""):
    root.mkdir(parents=True)
    shutil.copy(PAPER / "ijcai27.sty", root / "ijcai27.sty")
    shutil.copy(PAPER / "named.bst", root / "named.bst")
    write(root / "main.tex", SYNTHETIC_MAIN)
    text = " ".join(["Crop supervision changes the student."] * 40)
    body = "\\section{Body}\n" + "\n\n".join([text] * paragraphs)
    write(root / "sections/body.tex", body + "\n" + extra + "\nSee~\\cite{known}.\n")
    write(root / "refs.bib", "@article{known, title={T}, author={Doe, A.}, "
                             "journal={J}, year={2020}}\n")
    return root


@pytest.mark.skipif(not HAS_TEX, reason="needs TeX Live or Tectonic")
def test_failed_build_reports_tex_error_with_old_outputs(check, tmp_path):
    paper, outdir = tmp_path / "paper", tmp_path / "build"
    write(paper / "main.tex", r"""\documentclass{article}
\begin{document}
\NoSuchPaperCommand
\end{document}
""")
    for ext in ("pdf", "aux", "log", "blg"):
        write(outdir / f"main.{ext}", "stale")
    with pytest.raises(check.CheckError, match="Undefined control sequence"):
        check.build(paper, "main.tex", outdir)
    assert (outdir / "main.pdf").read_text() == "stale"


@requires_paper_build
def test_build_detects_overlong_body_and_leaks(check, tmp_path, capsys):
    paper = synthetic_paper(tmp_path / "paper", 70,
                            extra="Code at \\url{https://github.com/jroe/project} "
                                  "\\pending{numbers} and Table~\\ref{tab:none}.")
    status = check.main(["--paper-dir", str(paper), "--no-git-terms", "--term", "jroe",
                         "--outdir", str(tmp_path / "build"), "--json"])
    assert status == 1
    report = check.json.loads(capsys.readouterr().out)
    assert report["body_pages"] > 7
    assert any(item["where"] == "body" for item in report["page_findings"])
    categories = {item["category"] for item in report["anonymity"]}
    assert {"identity term", "code-hosting link"} <= categories
    assert report["missing_sections"] == ["sections/intro.tex"]
    assert [item["detail"] for item in report["pending"]] == ["numbers"]
    assert [item["detail"] for item in report["undefined"]] == ["tab:none"]
    assert report["question_marks"]


@requires_paper_build
def test_build_passes_short_anonymous_paper(check, tmp_path, capsys):
    paper = synthetic_paper(tmp_path / "paper", 3)
    status = check.main(["--paper-dir", str(paper), "--no-git-terms",
                         "--outdir", str(tmp_path / "build")])
    out = capsys.readouterr().out
    assert status == 0, out
    assert "Page limit: OK" in out and "Anonymity: OK" in out


@requires_paper_build
@pytest.mark.parametrize("unresolved", [True, False])
def test_strict_sync_checks_both_pdfs(check, tmp_path, capsys, unresolved):
    paper = synthetic_paper(tmp_path / "paper", 1)
    write(paper / "sections/intro.tex", "Main introduction.")
    supplement = r"Supplementary results." + (r" See~\ref{tab:missing}." if unresolved else "")
    write(paper / "supplementary.tex", SYNTHETIC_MAIN.replace(r"\inputsection{intro}", supplement))
    main_pdf = write(paper / "main.pdf", "old main")
    supplement_pdf = write(paper / "supplementary.pdf", "old supplement")

    status = check.main(["--paper-dir", str(paper), "--no-git-terms", "--strict", "--sync", "--json"])
    report = check.json.loads(capsys.readouterr().out)
    assert not report["undefined"]
    if unresolved:
        assert status == 1
        assert [item["detail"] for item in report["supplement"]["undefined"]] == ["tab:missing"]
        assert main_pdf.read_bytes() == b"old main"
        assert supplement_pdf.read_bytes() == b"old supplement"
    else:
        assert status == 0, report
        assert "Main introduction." in " ".join(check.pdf_pages_text(main_pdf))
        assert "Supplementary results." in " ".join(check.pdf_pages_text(supplement_pdf))
