"""Check paper numbers and generated-table sources without compiling LaTeX.

    % verify: outputs/results.json :: result.h1.contrasts[0].ci = [-1.25, 2.00] fmt=.2f
    The interval is $[-1.25, 2.00]$.

An assertion may continue on adjacent comment lines. It binds to inline text
before the comment, or to the following TeX statement. Paths are repository
relative. Selectors are JSON Pointers or dotted keys with array indices and
double-quoted bracket keys. A two-element JSON array denotes an interval.
Scale defaults to 1. Omitting fmt keeps the unrounded decimal digits. The
formats .2f, .4f and int round decimal ties away from zero after scaling.
"""
import argparse
from dataclasses import asdict, dataclass, field
from decimal import Decimal, DecimalException, ROUND_HALF_UP, localcontext
import json
from pathlib import Path, PureWindowsPath
import re
import sys

if __name__ == "__main__" and not __package__:
    from paper_check import PENDING_RE, balanced_argument, strip_comment
else:
    from tools.paper_check import PENDING_RE, balanced_argument, strip_comment


ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper/ijcai2027"
VERIFY = re.compile(r"^verify\s*:\s*", re.I)
SOURCE = re.compile(r"^source\s*:\s*", re.I)
NUMBER = (r"(?:[+−-]|\$[+-]\$\s*)?(?:(?:\d{1,3}(?:(?:,|\{,\})\d{3})+|\d+)"
          r"(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?")
INTERVAL = rf"\[\s*({NUMBER})\s*,\s*({NUMBER})\s*\]"
BODY_VALUE = re.compile(INTERVAL + rf"|(?<![\w.+-])({NUMBER})(?!\w|\.\d)")
LITERAL = rf"(?:{INTERVAL}|{NUMBER})"
ASSERTION = re.compile(
    rf"(?P<source>.+?)\s*::\s*(?P<key>.*?)\s*=\s*(?P<expected>\${LITERAL}\$|{LITERAL})"
    r"(?P<options>(?:\s+.*)?)$"
)
KEY = re.compile(r'(?:^|\.)(?P<name>[^.\[\]\s]+)|\[\s*(?:(?P<index>0|[1-9]\d*)|'
                 r'(?P<quoted>"(?:[^"\\]|\\.)*"))\s*\]')
FOOTNOTE = re.compile(r"\\footnote(?:\s*\[[^\]]*\])?\s*\{")
METADATA = re.compile(r"\\(?:label|(?:eq|page)?ref|cite\w*|input|include|url|path|nolinkurl)\s*"
                      r"(?:\[[^\]]*\]\s*)*\{")
STATEMENT_END = re.compile(r"[.!?](?=\s|$)|[。！？]|\\\\|\\par\b")
ABBREV_NEVER_END = frozenset({
    "fig", "figs", "tab", "tabs", "sec", "secs", "app", "eq", "eqs",
    "ref", "refs", "no", "nos", "vs", "cf", "e.g", "i.e", "dr", "prof",
})
STANDALONE_COMMAND = re.compile(
    r"^\\(?:label|caption|(?:sub)*section|(?:sub)*paragraph|begin|end|"
    r"input|include|inputsection|bibliography|bibliographystyle|title|author)\*?"
    r"(?:\[[^\]]*\])?\{.*\}$"
)
PROSE_CONTINUATION = re.compile(
    r"^(?:[a-z(\[,;:—–\-]|\\(?:emph|textit|textbf|texttt|mathrm|text|cite\w*|(?:eq|page)?ref)\b|\$)"
)
VALUE_AT_LINE_END = re.compile(r"\d[\s\]}]*(?:\\,\s*)?(?:\\%|pp)?\s*$")
# Outside source fields a slash must introduce a path, rather than a division sign.
LOCAL_PATH = re.compile(
    r"(?<![\w.:/\\])(?:file:/+|[A-Za-z]:[/\\]|~[/\\]|\\\\(?=[\w.-]+\\)|"
    r"/(?=[\w.-]+(?:/|\.\w)))[^\s{}<>\"',;]+"
)
NONFINITE = re.compile(r"(?<![\w\\/.])[-+]?(?:nan|inf(?:inity)?)(?![\w/]|\.\w)", re.I)
REF_TOKEN = re.compile(
    r"\\(texttt|path|nolinkurl|url|detokenize)\s*\{([^{}]+)\}"
    r"|\x60([^\x60]+)\x60|\"([^\"]+)\"|([^\s,;{}()\[\]\x60\"<>]+)"
)


@dataclass
class Report:
    tex_files_scanned: int = 0
    assertions_checked: int = 0
    assertions_passed: int = 0
    generated_tables: int = 0
    table_source_references: int = 0
    failures: list[dict] = field(default_factory=list)
    missing_sources: list[dict] = field(default_factory=list)
    pending_files: dict[str, int] = field(default_factory=dict)

    def exit_code(self, strict=False):
        return int(bool(self.failures or self.missing_sources or (strict and self.pending_files)))


def lookup(data, selector):
    if selector.startswith("/") or not selector:
        if re.search(r"~(?![01])", selector):
            raise ValueError("invalid ~ escape in JSON Pointer")
        parts = [p.replace("~1", "/").replace("~0", "~") for p in selector.split("/")[1:]]
        pointer = True
    else:
        parts = []
        pos = 0
        while pos < len(selector):
            match = KEY.match(selector, pos)
            if not match or (pos == 0 and selector.startswith(".")):
                raise ValueError(f"invalid selector at {selector[pos:]!r}")
            name, index, quoted = match.groups()
            parts.append(name if name is not None else json.loads(quoted or index))
            pos = match.end()
        pointer = False

    for part in parts:
        if isinstance(data, list):
            if pointer and re.fullmatch(r"0|[1-9]\d*", part):
                part = int(part)
            if not isinstance(part, int) or part >= len(data):
                raise ValueError(f"invalid or missing JSON array index {part!r}")
        elif not isinstance(data, dict) or part not in data:
            raise ValueError(f"missing JSON key {part!r}")
        data = data[part]
    return data


def format_value(value, scale, fmt):
    values = value if isinstance(value, list) else [value]
    if isinstance(value, list) and len(values) != 2:
        raise ValueError("an interval requires two numeric endpoints")
    result = []
    for item in values:
        if not isinstance(item, Decimal) or not item.is_finite():
            raise ValueError(f"expected a finite JSON number, found {item!r}")
        with localcontext() as ctx:
            ctx.prec = max(ctx.prec, len(item.as_tuple().digits))
            ctx.rounding = ROUND_HALF_UP
            scaled = item.scaleb(2) if scale == "100" else item
            formatted = format(scaled, ".0f" if fmt == "int" else fmt)
            if Decimal(formatted) == 0 and formatted.startswith("-"):
                formatted = formatted[1:]
            result.append(formatted)
    return result[0] if len(result) == 1 else f"[{result[0]}, {result[1]}]"


def tex_numbers(text):
    text = text.replace("−", "-").replace("{,}", ",")
    text = re.sub(r"\\[,;:! ]|~", " ", text)
    text = re.sub(r"\$\s*([+-])\s*\$", r" \1", text).replace("$", " ")
    text = re.sub(r"([+-])\s+(?=[\d.])", r"\1", text)
    return text.replace(r"\left[", "[").replace(r"\right]", "]")


def arguments(text, pattern):
    """Yield each non-overlapping command, its argument and the ending offset."""
    pos = 0
    while match := pattern.search(text, pos):
        content, pos = balanced_argument(text, match.end() - 1)
        yield match, content, pos


def mask_arguments(text, pattern):
    chars = list(text)
    for match, _, end in arguments(text, pattern):
        chars[match.start():end] = re.sub(r"[^\n]", " ", text[match.start():end])
    return "".join(chars)


def displayed_values(text):
    """Yield whole scalar and interval spellings, preserving signs and precision."""
    for match in BODY_VALUE.finditer(tex_numbers(text)):
        numbers = [part.removeprefix("+").replace(",", "") for part in match.groups() if part]
        if len(numbers) == 2:
            yield f"[{numbers[0]}, {numbers[1]}]"
        yield from numbers


def source_file(root, source, where, report):
    try:
        if (not source or PureWindowsPath(source).anchor or source.startswith(("~", "/"))
                or "://" in source):
            raise ValueError("expected a repository-relative source path")
        path = (root / source).resolve()
        if not path.is_relative_to(root):
            raise ValueError("source resolves outside the repository")
        if path.is_file():
            return path
        report.missing_sources.append({**where, "source": source})
    except (ValueError, OSError, RuntimeError) as error:
        report.failures.append({**where, "source": source, "error": str(error)})
    return None


def assertion_text(lines, start, text):
    end = start
    for index in range(start + 1, len(lines)):
        code, comment = lines[index]
        if code.strip() or not comment or VERIFY.match(comment) or SOURCE.match(comment):
            break
        if ASSERTION.fullmatch(text) and not re.match(r"\[?\w+\s*=", comment):
            break
        text = text.removesuffix("\\").rstrip() + " " + comment
        end = index
    return text.strip(), end


def _is_abbreviation_dot(body, dot_pos, lines=None, index=None):
    if body[dot_pos] != ".":
        return False
    prefix = body[:dot_pos]
    match = re.search(r"(?:^|[\s(~\[{])([A-Za-z.]+)$", prefix)
    if not match:
        return False
    token = match.group(1).lower()
    if token in ABBREV_NEVER_END:
        return True
    after = body[dot_pos + 1:]
    if token == "etc" or re.search(r"\bet\s+al$", prefix, re.I):
        if after.strip():
            return bool(re.match(r"^\s*(?:[a-z0-9(\[,;~]|\\(?:cite\w*|(?:eq|page)?ref)\b)", after))
        return lines is not None and index is not None and _next_code_continues(lines, index)
    return False


def _next_code_continues(lines, index):
    for j in range(index + 1, len(lines)):
        code, comment = lines[j]
        code = code.strip()
        if not code:
            if not comment or VERIFY.match(comment):
                return False
            continue
        if re.match(r"\\(?:begin|end|(?:sub)*section|paragraph|item)\b", code):
            return False
        return bool(PROSE_CONTINUATION.match(code))
    return False


def statement(lines, start):
    inline = lines[start][0].strip()
    if inline:
        return start + 1, inline
    first, body = None, ""
    for index in range(start + 1, len(lines)):
        code, comment = lines[index]
        code = code.strip()
        if not code:
            if body and (not comment or VERIFY.match(comment)):
                break
            continue
        if body and re.match(r"\\(?:begin|end|(?:sub)*section|paragraph|item)\b", code):
            break
        if first is None:
            first = index + 1
        offset = len(body)
        body = (body + " " + code).lstrip()
        for stop in STATEMENT_END.finditer(body, offset):
            if not open_group(body[:stop.start()]) and not _is_abbreviation_dot(body, stop.start(), lines, index):
                return first, body[:stop.end()]
        command_ended = bool(STANDALONE_COMMAND.match(body))
        if not open_group(body) and (
            command_ended or "&" in code
            or (VALUE_AT_LINE_END.search(tex_numbers(code)) and not _next_code_continues(lines, index))
        ):
            break
    return first, body


def open_group(text):
    text = re.sub(r"\\[{}$]", "", text)
    return (text.count("{") > text.count("}") or text.count("[") > text.count("]")
            or text.count("$") % 2 or text.count(r"\(") > text.count(r"\)"))


def check_assertion(text, body_line, body, where, root, cache, report):
    report.assertions_checked += 1
    detail = dict(where)
    try:
        match = ASSERTION.fullmatch(text)
        if not match:
            raise ValueError(f"malformed verify assertion: {text}")
        source, key, expected = match.group("source", "key", "expected")
        detail.update(source=source, key=key, expected=expected, body_line=body_line, body=body)
        options = {}
        for token in match["options"].split():
            option = token[1:-1] if token.startswith("[") and token.endswith("]") else token
            if not re.fullmatch(r"scale=(?:1|100)|fmt=(?:\.2f|\.4f|int)", option):
                raise ValueError(f"invalid verify option {token!r}")
            name, setting = option.split("=")
            if name in options:
                raise ValueError(f"duplicate verify option {name!r}")
            options[name] = setting
        path = source_file(root, source, detail, report)
        if path is None:
            return
        if path not in cache:
            cache[path] = json.loads(path.read_bytes(), parse_float=Decimal, parse_int=Decimal,
                                     parse_constant=Decimal)
        value = lookup(cache[path], key)
        actual = format_value(value, options.get("scale", "1"), options.get("fmt", "f"))
        raw = "[" + ", ".join(map(str, value)) + "]" if isinstance(value, list) else str(value)
        detail.update(json_value=raw, formatted=actual)
        if actual != next(displayed_values(expected)):
            raise ValueError("annotation differs from the formatted JSON value")
        if actual not in displayed_values(mask_arguments(body, METADATA)):
            raise ValueError("formatted JSON value absent from adjacent TeX")
        report.assertions_passed += 1
    except (ValueError, OSError, DecimalException) as error:
        report.failures.append({**detail, "error": str(error)})


def table_sources(text, line, declared=False):
    """Extract quoted, TeX-wrapped and bare file citations from a source field or footnote."""
    text = re.sub(r"\\([_%#& ])", r"\1", text.replace(r"\allowbreak{}", ""))
    prefix = re.match(r"\s*sources?\s*:\s*", text, re.I)
    if prefix:
        line += text.count("\n", 0, prefix.end())
        text = text[prefix.end():].rstrip().removesuffix(".")
    # The generators put one literal path per Source line, including embedded spaces.
    if (declared or prefix) and not re.search(r'[{}"\x60,;]|\.\w+\.?\s+\S', text):
        if text.strip():
            yield line, text.strip()
        return
    for match in REF_TOKEN.finditer(text):
        command, wrapped, backticked, quoted, bare = match.groups()
        if bare and re.fullmatch(r"\\[A-Za-z]+|(?:[A-Za-z]\.){2,}", bare):
            continue
        path = (wrapped or backticked or quoted or bare).rstrip(".:")
        marked = re.search(r"\bsources?\s*:\s*$", text[:match.start()], re.I)
        if not (declared or marked) and path == "/":
            continue
        relative = "/" in path.strip("/") and not re.fullmatch(r"[\d.+-]+(?:/[\d.+-]+)+", path)
        is_file = (re.search(r"\.[A-Za-z]\w*$", path) or PureWindowsPath(path).anchor
                   or relative or marked or command in {"path", "url", "nolinkurl"})
        if is_file or (declared and path and path not in {"and", "&"}):
            yield line + text.count("\n", 0, match.start()), path


def check_table(lines, code_text, file, root, report, verify_lines):
    report.generated_tables += 1

    def check_refs(refs):
        for line, ref in refs:
            report.table_source_references += 1
            source_file(root, ref, {"file": file, "line": line}, report)

    # Remove footnotes from cell text while retaining offsets and physical line numbers.
    for match, note, _ in arguments(code_text, FOOTNOTE):
        line = code_text.count("\n", 0, match.end() - 1) + 1
        check_refs(table_sources(note, line))
    cells = mask_arguments(code_text, FOOTNOTE)
    values = mask_arguments(cells, PENDING_RE).split("\n")
    for line, ((_, comment), cell) in enumerate(zip(lines, cells.split("\n")), 1):
        where = {"file": file, "line": line}
        marker = SOURCE.match(comment)
        if marker:
            refs = list(table_sources(comment[marker.end():], line, declared=True))
            if not refs:
                report.failures.append({**where, "error": "empty source citation"})
            check_refs(refs)
        scan = cell if marker or line in verify_lines else f"{cell} {comment}"
        for leak in LOCAL_PATH.finditer(scan):
            report.failures.append({**where, "source": leak[0], "error": "local path in table"})
        for token in NONFINITE.finditer(values[line - 1]):
            report.failures.append({**where, "error": f"bare non-finite value {token[0]}"})


def verify_paper(paper_dir, repo_root=None):
    paper_dir = Path(paper_dir).resolve()
    if repo_root is None:
        # Source archives also use <repository>/paper/<venue>.
        fallback = paper_dir.parent.parent if paper_dir.parent.name == "paper" else paper_dir
        if paper_dir.name == "paper":
            fallback = paper_dir.parent
        repo_root = next((p for p in (paper_dir, *paper_dir.parents) if (p / ".git").exists()),
                         fallback)
    root = Path(repo_root).resolve()
    report = Report()
    cache = {}
    for path in sorted(p for p in paper_dir.rglob("*.tex") if p.is_file()):
        name = path.relative_to(paper_dir)
        file = name.as_posix()
        report.tex_files_scanned += 1
        try:
            raw_lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeError) as error:
            report.failures.append({"file": file, "line": 1, "error": str(error)})
            continue
        lines = []
        for raw in raw_lines:
            code = strip_comment(raw)
            lines.append((code, raw[len(code) + 1:].strip()))
        code_text = "\n".join(code for code, _ in lines)
        pending = len(PENDING_RE.findall(code_text))
        if pending:
            report.pending_files[file] = pending
        verify_lines = set()
        for index, (_, comment) in enumerate(lines):
            marker = VERIFY.match(comment)
            if marker:
                text, end = assertion_text(lines, index, comment[marker.end():])
                verify_lines.update(range(index + 1, end + 2))
                body_line, body = statement(lines, index)
                check_assertion(text, body_line, body, {"file": file, "line": index + 1},
                                root, cache, report)
        if (len(name.parts) >= 3 and name.parts[0] == "tables"
                and name.parts[1].startswith("generated")):
            check_table(lines, code_text, file, root, report, verify_lines)
    if not report.tex_files_scanned:
        report.failures.append({"file": str(paper_dir), "line": 1, "error": "no .tex files found"})
    for items in (report.failures, report.missing_sources):
        items.sort(key=lambda item: (item["file"], item["line"]))
    return report


def print_report(report):
    print(f"TeX files scanned: {report.tex_files_scanned}")
    print(f"Assertions passed: {report.assertions_passed}/{report.assertions_checked}")
    print(f"Generated tables: {report.generated_tables} "
          f"({report.table_source_references} source references)")
    print(f"Failures: {len(report.failures)}")
    for item in report.failures:
        print(f"  {item['file']}:{item['line']}: {item['error']}")
        if "source" in item:
            print("    Source:", item["source"] + (" :: " + item["key"] if "key" in item else ""))
        if "formatted" in item:
            body = f"line {item['body_line']}: {item['body']}" if item["body_line"] else "<absent>"
            print(f"    TeX: {body}")
            print(f"    Annotation: {item['expected']}  JSON: {item['json_value']}  "
                  f"Formatted: {item['formatted']}")
    print(f"Missing sources: {len(report.missing_sources)}")
    for item in report.missing_sources:
        print(f"  {item['file']}:{item['line']}: {item['source']}")
    print(f"Pending placeholders: {sum(report.pending_files.values())} in {len(report.pending_files)} file(s)")
    for file, count in report.pending_files.items():
        print(f"  {file}: {count}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--paper-dir", type=Path, default=PAPER)
    parser.add_argument("--repo-root", type=Path, default=None,
                        help="repository root used to resolve source paths (auto-detected by default)")
    parser.add_argument("--json", type=Path, metavar="OUT.json", help="also write a JSON report")
    parser.add_argument("--strict", action="store_true", help="also fail on pending placeholders")
    args = parser.parse_args(argv)
    report = verify_paper(args.paper_dir, repo_root=args.repo_root)
    print_report(report)
    if args.json:
        try:
            args.json.write_text(json.dumps(asdict(report), indent=2, ensure_ascii=False) + "\n",
                                 encoding="utf-8")
        except OSError as error:
            print(f"Cannot write JSON report: {error}", file=sys.stderr)
            return 1
    return report.exit_code(args.strict)


if __name__ == "__main__":
    sys.exit(main())
