"""Preserve the accepted chart/workbook bytes lost by Artifact Tool export.

No chart is authored here. The adapter rejects any changed chart semantics and
copies the original chart, relationship and workbook verbatim. All other
presentation content remains the public-API-authored export.
"""
import hashlib
import json
from copy import copy
from pathlib import Path
import posixpath
import re
import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile

C = "http://schemas.openxmlformats.org/drawingml/2006/chart"
R = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
ET.register_namespace("", CT)
EXPECTED = "25d3ad83477c75541591f209f6bb435fbe489f6d7f57f4fd62ae9fc4db41b8fd"


def semantics(element):
    return (
        element.tag,
        sorted(element.attrib.items()),
        (element.text or "").strip(),
        [semantics(child) for child in element if child.tag != f"{{{C}}}externalData"],
    )


def restore(source_path, input_path, output_path, expected_sha=EXPECTED):
    if output_path.exists() or output_path.resolve() in {
        source_path.resolve(), input_path.resolve()
    }:
        raise RuntimeError("Use a new private packaging destination")
    # Later dated decks provide their own explicit accepted identity. Omitting
    # it retains the original source guard for the historical build command.
    assert hashlib.sha256(source_path.read_bytes()).hexdigest() == expected_sha
    with ZipFile(source_path) as source, ZipFile(input_path) as candidate:
        charts = [n for n in source.namelist() if re.fullmatch(r"ppt/(slides/)?charts/chart\d+\.xml", n)]
        assert len(charts) == 1, charts
        copied = set()
        for chart in charts:
            assert semantics(ET.fromstring(source.read(chart))) == semantics(
                ET.fromstring(candidate.read(chart))
            ), "Chart meaning changed; do not restore over an authored change"
            rel = posixpath.join(posixpath.dirname(chart), "_rels", posixpath.basename(chart) + ".rels")
            relationships = ET.fromstring(source.read(rel))
            packages = [e for e in relationships if e.get("Type", "").endswith("/package")]
            assert len(packages) == 1
            workbook = posixpath.normpath(posixpath.join(posixpath.dirname(chart), packages[0].get("Target")))
            assert workbook.startswith("ppt/embeddings/") and workbook.endswith(".xlsx")
            copied.update([chart, rel, workbook])
        content = ET.fromstring(candidate.read("[Content_Types].xml"))
        source_content = ET.fromstring(source.read("[Content_Types].xml"))
        workbook_types = [e for e in source_content if e.get("Extension") == "xlsx"]
        assert len(workbook_types) == 1
        existing = [e for e in content if e.get("Extension") == "xlsx"]
        if existing:
            assert existing[0].attrib == workbook_types[0].attrib
        else:
            content.append(workbook_types[0])
        with ZipFile(output_path, "x") as output:
            for entry in candidate.infolist():
                if entry.filename in copied:
                    continue
                payload = candidate.read(entry.filename)
                if entry.filename == "[Content_Types].xml":
                    payload = ET.tostring(content, encoding="utf-8", xml_declaration=True)
                output.writestr(copy(entry), payload)
            for name in sorted(copied):
                output.writestr(copy(source.getinfo(name)), source.read(name))
        with ZipFile(output_path) as output:
            for name in copied:
                assert output.read(name) == source.read(name), name
            for name in candidate.namelist():
                if name not in copied and name != "[Content_Types].xml":
                    assert output.read(name) == candidate.read(name), name
    return {"sourcePartsRestoredVerbatim": sorted(copied), "otherPartsUnchanged": True}


if __name__ == "__main__":
    if len(sys.argv) not in (4, 5):
        raise SystemExit("Usage: source.pptx input.pptx output.pptx [expected-source-sha256]")
    expected_sha = sys.argv[4] if len(sys.argv) == 5 else EXPECTED
    print(json.dumps(restore(*map(Path, sys.argv[1:4]), expected_sha=expected_sha)))
