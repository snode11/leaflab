"""Static checks for adjacent numerical claims and generated-table provenance."""
import json
import os
import re
import subprocess
import sys

import pytest

from tools import paper_verify_numbers as verify


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


@pytest.fixture
def paper(tmp_path):
    write(tmp_path / "outputs/data.json", """{
        "rate": 0.02675, "count": 1000, "delta": -1.245,
        "ci": [-0.01245, 0.02], "raw": 1.23456789012345678901234567895,
        "contrasts": {"E1/cub/dinov2/crop_replay-crop_replay_vfixed": {"mean_pp": 3.14159}},
        "result": {"h1": {"contrasts": [{"point_estimate_pp": -0.98765}]}},
        "a/b~c": {"": [2]}
    }""")
    return tmp_path / "paper/ijcai2027"


def run_cli(paper, out, *args):
    result = subprocess.run(
        [sys.executable, "-B", str(verify.ROOT / "tools/paper_verify_numbers.py"),
         "--paper-dir", str(paper), "--json", str(out), *args],
        cwd=out.parent, env={**os.environ, "PATH": ""}, capture_output=True, text=True,
        check=False,
    )
    assert out.is_file(), result.stderr
    return result, json.loads(out.read_text(encoding="utf-8"))


def test_exact_values_units_selectors_and_both_annotation_positions(paper):
    write(paper / "sections/claims.tex", r"""
% verify: outputs/data.json :: contrasts["E1/cub/dinov2/crop_replay-crop_replay_vfixed"].mean_pp = 3.1416 fmt=.4f
\textbf{3.1416} pp.
% verify: outputs/data.json :: result.h1.contrasts[0].point_estimate_pp = -0.9877 fmt=.4f
% A prose comment between the annotation and the claim.
The difference was $-$0.9877 pp.
% verify:
%   outputs/data.json ::
%   rate = 2.68
%   [scale=100] [fmt=.2f]

It increased by $2.68$\%.
There were $1{,}000$ images. % verify: outputs/data.json :: /count = 1,000 fmt=int
Two seeds (2). % verify: outputs/data.json :: /a~1b~0c//0 = 2
Value 1.23456789012345678901234567895. % verify: outputs/data.json :: raw = 1.23456789012345678901234567895
""")
    report = verify.verify_paper(paper)
    assert report.failures == report.missing_sources == []
    assert report.assertions_checked == report.assertions_passed == 6
    assert report.exit_code(strict=True) == 0


@pytest.mark.parametrize(("number", "options", "printed"), [
    ("1.00499999999999999999999999999", "fmt=.2f", "1.00"),
    ("1.005", "fmt=.2f", "1.01"),
    ("-1.005", "fmt=.2f", "-1.01"),
    ("0.0001005", "scale=100 fmt=.4f", "0.0101"),
    ("-1.5", "fmt=int", "-2"),
])
def test_round_after_scaling_exact_json_decimals(paper, number, options, printed):
    write(paper.parents[1] / "tie.json", number)
    write(paper / "a.tex", f"% verify: tie.json :: = {printed} {options}\nValue {printed}.")
    report = verify.verify_paper(paper)
    assert report.assertions_passed == 1, report.failures


def test_annotation_accepts_the_same_numeric_typography_as_tex(paper):
    write(paper / "a.tex", r"""Count $1{,}000$. % verify: outputs/data.json :: count = 1{,}000 fmt=int
Gain $-1.25$. % verify: outputs/data.json :: delta = $-$1.25 fmt=.2f
CI $[-1.25,2.00]$. % verify: outputs/data.json :: ci = $[-1.25, 2.00]$ scale=100 fmt=.2f
""")
    report = verify.verify_paper(paper)
    assert report.assertions_passed == 3, report.failures


@pytest.mark.parametrize(("body", "passed"), [
    (r"A CI of $[-1.25, 2.00]$.", True),
    (r"A CI of [$-$1.25,+2.00].", True),
    ("A CI of $[-1.25,\n2.00]$.", True),
    (r"A CI of $[2.00, -1.25]$.", False),
    (r"The two values are $-1.25$ and $2.00$.", False),
    (r"The CI is $[-1.250, 2.00]$.", False),
])
def test_interval_requires_both_endpoints_in_order(paper, body, passed):
    write(paper / "a.tex",
          "% verify: outputs/data.json :: ci = [-1.25,\n% 2.00] fmt=.2f scale=100\n" + body)
    report = verify.verify_paper(paper)
    assert report.assertions_passed == int(passed), report.failures
    assert report.exit_code() == int(not passed)


@pytest.mark.parametrize("wrong", [
    r"$1.25$", r"$-11.25$", r"$-1.250$", r"$-1.25e-2$", r"$-1{,}250$", r"$-1.24$",
])
def test_body_drift_reports_exact_location_and_json(paper, tmp_path, wrong):
    body = f"Gain {wrong}."
    write(paper / "sections/drift.tex",
          f"% verify: outputs/data.json :: delta = -1.25 fmt=.2f\n% -1.25\n{body}\nLater -1.25.")
    result, report = run_cli(paper, tmp_path / "report.json")
    assert result.returncode == 1
    assert report["assertions_passed"] == 0
    failure, = report["failures"]
    assert (failure["file"], failure["line"], failure["body_line"]) == ("sections/drift.tex", 1, 3)
    assert (failure["expected"], failure["body"], failure["json_value"], failure["formatted"]) == (
        "-1.25", body, "-1.245", "-1.25")
    assert "sections/drift.tex:1" in result.stdout and body in result.stdout and "-1.245" in result.stdout


def test_stale_annotation_and_inline_target_cannot_borrow_from_next_line(paper):
    write(paper / "a.tex", r"""Result $-1.24$. % verify: outputs/data.json :: delta = -1.24 fmt=.2f
Gain $1.25$. % verify: outputs/data.json :: delta = -1.25 fmt=.2f
Next $-1.25$.
% verify: outputs/data.json :: count = 1000 fmt=int
% 1000 appears only in a comment.
""")
    report = verify.verify_paper(paper)
    assert report.assertions_checked == 3 and report.assertions_passed == 0
    stale, inline, absent = report.failures
    assert stale["formatted"] == "-1.25" and stale["expected"] == "-1.24"
    assert inline["body_line"] == 2 and inline["body"] == "Gain $1.25$."
    assert absent["body_line"] is None and not absent["body"]


def test_bind_wrapped_prose_but_exclude_later_sentences_and_hidden_labels(paper):
    write(paper / "body.tex", r"""% verify: outputs/data.json :: delta = -1.25 fmt=.2f
Across five seeds, the observed difference was
$-$ 1.25 pp.
% verify: outputs/data.json :: delta = -1.25 fmt=.2f
The change was $1.25$. A different change was $-1.25$.
% verify: outputs/data.json :: count = 1000 fmt=int
\label{tab:1000}
Next there were 1000 images.
% verify: outputs/data.json :: count = 1000 fmt=int
See \ref{tab:1000} for the results.
% verify: outputs/data.json :: delta = -1.25 fmt=.2f
Gain $-1.24$\,pp
Unrelated gain $-1.25$\,pp
""")
    report = verify.verify_paper(paper)
    assert report.assertions_passed == 1
    assert [i["body"] for i in report.failures] == [
        "The change was $1.25$.", r"\label{tab:1000}", r"See \ref{tab:1000} for the results.",
        r"Gain $-1.24$\,pp",
    ]


@pytest.mark.parametrize(("spec", "reason"), [
    ("result.h1.absent = 0", "missing JSON key"),
    ("result.h1.contrasts[1].point_estimate_pp = 0", "array index"),
    ("result..h1 = 0", "invalid selector"),
    ("/a~2b = 0", "JSON Pointer"),
    ("count = 1000 scale=10", "invalid verify option"),
    ("count = 1000 fmt=.2f fmt=int", "duplicate verify option"),
    ("count", "malformed verify assertion"),
])
def test_bad_lookup_or_directive_reports_a_failure(paper, spec, reason):
    write(paper / "bad.tex", "% verify: outputs/data.json :: " + spec + "\nValue 0.")
    report = verify.verify_paper(paper)
    issue, = report.failures
    assert (issue["file"], issue["line"]) == ("bad.tex", 1)
    assert reason in issue["error"] and report.exit_code() == 1


def test_generated_sources_and_missing_citations_from_both_mechanisms(paper, tmp_path):
    write(tmp_path / "outputs/数据/with space.npz", "fixture")
    write(tmp_path / "outputs/aux_data.csv", "fixture")
    write(paper / "tables/generated_detail/nested/t.tex", r"""% Source: outputs/data.json
% source: outputs/first.json, outputs/second.json
Value \footnote{From \texttt{outputs/aux\_data.csv} and
  \path{outputs/数据/with space.npz}. See also outputs/missing.md.}
% \footnote{outputs/commented.json}
\footnotesize Text.
""")
    write(paper / "sections/a.tex", "% verify: outputs/absent.json :: value = 1\nValue 1.")
    write(paper / "tables/manual.tex", "% Source: not-generated.json\n")
    result, report = run_cli(paper, tmp_path / "report.json")
    assert result.returncode == 1
    assert report["tex_files_scanned"] == 3 and report["generated_tables"] == 1
    assert report["table_source_references"] == 6
    table = "tables/generated_detail/nested/t.tex"
    assert [(i["file"], i["line"], i["source"]) for i in report["missing_sources"]] == [
        ("sections/a.tex", 1, "outputs/absent.json"),
        (table, 2, "outputs/first.json"), (table, 2, "outputs/second.json"),
        (table, 4, "outputs/missing.md"),
    ]
    assert report["failures"] == []


def test_local_paths_nonfinite_cells_and_repo_escape(paper, tmp_path):
    (tmp_path / "via-link.json").symlink_to(verify.PAPER / "README.md")
    write(paper / "tables/generated/t.tex", r"""% Source: /tmp/private/data.json
\footnote{\path{C:\Users\writer\data.json}}
% Source: via-link.json
% built under /Users/author/work
NaN & -Inf & +Infinity \\
% NaN is mentioned in an editorial comment.
Inference & \inf & \infty \\
""")
    report = verify.verify_paper(paper)
    assert report.exit_code() == 1 and report.missing_sources == []
    assert {(i["line"], i.get("source")) for i in report.failures} == {
        (1, "/tmp/private/data.json"), (2, r"C:\Users\writer\data.json"),
        (3, "via-link.json"), (4, "/Users/author/work"), (5, None),
    }
    assert len([i for i in report.failures if i["line"] == 5]) == 3


def test_table_citations_with_spaces_nested_markup_and_explicit_placeholders(paper, tmp_path):
    write(tmp_path / "outputs/crop data.csv", "fixture")
    write(tmp_path / "outputs/MANIFEST", "fixture")
    write(paper / "tables/generated/t.tex", r"""% Source: outputs/crop data.csv
\footnote{For 2/5 seeds, see e.g. \texttt{\detokenize{outputs/crop data.csv}}.}
\footnote{Source: outputs/MANIFEST}
\footnote{Source: outputs/crop data.csv.}
\pending{NaN (missing)} & \pending{no finite value
  (Inf)} & \infty & MR / Top-1 \\
% verify: outputs/data.json ::
% /result/h1/contrasts/0/point_estimate_pp = -0.99 fmt=.2f
Rounded difference & $-0.99$ \\
""")
    report = verify.verify_paper(paper)
    assert report.failures == report.missing_sources == []
    assert report.table_source_references == 4 and report.assertions_passed == 1
    assert report.pending_files == {"tables/generated/t.tex": 2}


@pytest.mark.parametrize("payload", ["{}", "null", "true", '"0.50"', "NaN", "Infinity", "[0.50]"])
def test_nonnumeric_or_nonfinite_json_cannot_satisfy_a_claim(paper, tmp_path, payload):
    write(tmp_path / "value.json", payload)
    write(paper / "numbers.tex", "% verify: value.json :: = 0.50 fmt=.2f\nValue 0.50.")
    report = verify.verify_paper(paper)
    assert report.assertions_passed == 0 and report.exit_code() == 1
    issue, = report.failures
    assert issue["source"] == "value.json" and issue["line"] == 1


def test_cli_report_and_strict_pending(paper, tmp_path):
    write(paper / "main.tex", r"""\newcommand{\pending}[1]{#1}
% \pending{comment}
Numbers \pending{} and \pending
{caption}. The rate is 2.68\%. % verify: outputs/data.json :: rate = 2.68 scale=100 fmt=.2f
""")
    for flags, filename, expected_status in [((), "normal.json", 0), (("--strict",), "strict.json", 1)]:
        result, report = run_cli(paper, tmp_path / filename, *flags)
        assert result.returncode == expected_status, result.stdout
        assert report["pending_files"] == {"main.tex": 2}
        assert report["assertions_passed"] == report["assertions_checked"] == 1
        assert "Assertions passed: 1/1" in result.stdout


def test_repository_paper_smoke(tmp_path):
    result, report = run_cli(verify.PAPER, tmp_path / "real.json")
    assert report["tex_files_scanned"] == len(list(verify.PAPER.rglob("*.tex")))
    tables = list((verify.PAPER / "tables").glob("generated*/**/*.tex"))
    assert tables and report["generated_tables"] == len(tables)
    # Returned products are Git-ignored. Check each generator citation against this checkout.
    citations = {
        (p.relative_to(verify.PAPER).as_posix(), line, m[1])
        for p in tables for line, text in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
        if (m := re.fullmatch(r"% Source: (outputs/\S+)", text))
    }
    missing = {(v["file"], v["line"], v["source"]) for v in report["missing_sources"]}
    assert citations and report["table_source_references"] >= len(citations)
    assert missing & citations == {c for c in citations if not (verify.ROOT / c[2]).is_file()}
    assert all(not (verify.ROOT / source).is_file() for _, _, source in missing)
    assert report["failures"] == []
    assert result.returncode == int(bool(missing))


def test_thin_space_intervals_negative_zero_wrapped_prose_abbreviations_and_repo_root(tmp_path):
    repo = tmp_path / "main_repo"
    separate_paper = tmp_path / "external_paper"
    write(repo / "outputs/metrics.json", json.dumps({
        "a": 1.234, "b": 4.561, "tiny_neg": -0.0001, "neg_half_zero": -0.4,
        "ci": [-1.46, 0.82],
    }))
    write(separate_paper / "sections/prose.tex", r"""
% verify: outputs/metrics.json :: ci = [-1.46, 0.82] fmt=.2f
The interval is $[-1.46,\,0.82]$ (and also $[-1.46,\;0.82]$).
% verify: outputs/metrics.json :: tiny_neg = 0.00 fmt=.2f
The difference is $0.00$\,pp.
% verify: outputs/metrics.json :: neg_half_zero = 0 fmt=int
There are $0$ regressions.
% verify: outputs/metrics.json :: a = 1.23 fmt=.2f
% verify: outputs/metrics.json :: b = 4.56 fmt=.2f
Crop replay improves CUB by 1.23 pp
and Aircraft by 4.56 pp.
% verify: outputs/metrics.json :: b = 4.56 fmt=.2f
\texttt{crop\_replay}
achieves 4.56 pp on Aircraft.
% verify: outputs/metrics.json :: b = 4.56 fmt=.2f
As shown in Fig. 1 and Sec. 3, Beyer et al.
report a gain of 4.56 pp.
""")
    write(separate_paper / "tables/generated/t.tex", "% Source: outputs/metrics.json\n1.23 \\\\\n")

    # Without --repo-root, sources in separate_paper are missing
    res_missing, rep_missing = run_cli(separate_paper, tmp_path / "missing.json")
    assert res_missing.returncode == 1 and rep_missing["missing_sources"]

    # With --repo-root pointing to main_repo, all assertions and table sources pass
    res_ok, rep_ok = run_cli(separate_paper, tmp_path / "ok.json", "--repo-root", str(repo))
    assert res_ok.returncode == 0, res_ok.stdout
    assert rep_ok["failures"] == [] and rep_ok["missing_sources"] == []
    assert rep_ok["assertions_checked"] == rep_ok["assertions_passed"] == 7
    assert rep_ok["table_source_references"] == 1
