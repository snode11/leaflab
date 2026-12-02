"""Read-only semantic custody check after a private native PowerPoint save.

PowerPoint renumbers package parts and auto-names formerly unnamed objects. Those
changes are not lost slide content. Compare relationship-resolved content by
slide/object ID rather than trusting matching ZIP filenames or a clean reopen.
"""
from argparse import ArgumentParser
from collections import Counter
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import posixpath
from zipfile import ZipFile
from lxml import etree as E

NS = {
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
}
DRAW = {"sp", "pic", "cxnSp", "graphicFrame", "grpSp"}


def xml(z, part):
    return E.fromstring(z.read(part))


def rels(z, owner):
    rp = posixpath.join(posixpath.dirname(owner), "_rels", posixpath.basename(owner) + ".rels")
    return {
        r.get("Id"): {
            "part": posixpath.normpath(posixpath.join(posixpath.dirname(owner), r.get("Target"))),
            "type": r.get("Type").rsplit("/", 1)[-1],
        }
        for r in xml(z, rp) if r.get("TargetMode") != "External"
    }


def slides(z):
    rr = rels(z, "ppt/presentation.xml")
    return [rr[x.get("{" + NS["r"] + "}id")]["part"]
            for x in xml(z, "ppt/presentation.xml").findall("p:sldIdLst/p:sldId", NS)]


def workbook_values(blob):
    with ZipFile(BytesIO(blob)) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            shared = ["".join(x.itertext()) for x in xml(z, "xl/sharedStrings.xml")]
        result = []
        wr = rels(z, "xl/workbook.xml")
        for sheet in xml(z, "xl/workbook.xml").findall("s:sheets/s:sheet", NS):
            part = wr[sheet.get("{" + NS["r"] + "}id")]["part"]
            cells = {}
            for cell in xml(z, part).findall(".//s:sheetData/s:row/s:c", NS):
                value = cell.findtext("s:v", namespaces=NS)
                kind = cell.get("t", "n")
                if kind == "s":
                    value = shared[int(value)]
                elif kind == "inlineStr":
                    value = "".join(cell.xpath("s:is//s:t/text()", namespaces=NS))
                elif value is not None and kind == "n":
                    value = str(Decimal(value).normalize())
                cells[cell.get("r")] = [kind if kind not in ("inlineStr", "s") else "text", value,
                                        cell.findtext("s:f", namespaces=NS)]
            result.append([sheet.get("name"), cells])
        return result


def chart_values(z, part):
    root = xml(z, part)
    data = {
        # Native Office may serialize the same binary64 value with more digits:
        # -0.0692 -> -6.9199999999999998E-2. Require exact binary64 equality,
        # not an arbitrary tolerance, while all visible text stays byte-exact.
        "numbers": [float(v) for v in root.xpath(".//c:numCache//c:v/text()", namespaces=NS)],
        "strings": root.xpath(".//c:strCache//c:v/text()", namespaces=NS),
        "formulas": root.xpath(".//c:f/text()", namespaces=NS),
        "scales": [dict(x.attrib) for x in root.findall(".//c:scaling/*", NS)],
        "workbook": None,
    }
    external = root.find("c:externalData", NS)
    if external is not None:
        data["workbook"] = workbook_values(z.read(rels(z, part)[external.get("{" + NS["r"] + "}id")]["part"]))
    return data


def signature(z, part):
    root, rr = xml(z, part), rels(z, part)
    shapes = {}
    for shape in root.find("p:cSld/p:spTree", NS):
        kind = E.QName(shape).localname
        if kind not in DRAW:
            continue
        meta = shape.find(".//p:cNvPr", NS)
        transform = shape.find("p:spPr/a:xfrm", NS)
        if transform is None:
            transform = shape.find("p:xfrm", NS)
        pictures = ([shape] if kind == "pic" else shape.findall(".//p:pic", NS))
        image_hashes = []
        for pic in pictures:
            rid = pic.find("p:blipFill/a:blip", NS).get("{" + NS["r"] + "}embed")
            image_hashes.append(sha256(z.read(rr[rid]["part"])).hexdigest())
        charts = [chart_values(z, rr[c.get("{" + NS["r"] + "}id")]["part"])
                  for c in shape.findall(".//c:chart", NS)]
        shapes[meta.get("id")] = {
            "kind": kind,
            # PowerPoint supplies human-readable names for blank connectors/tables.
            "named": meta.get("name") or None,
            "transform": None if transform is None else {
                "attributes": dict(transform.attrib),
                "children": [[E.QName(x).localname, dict(x.attrib)] for x in transform],
            },
            "text": shape.xpath(".//a:t/text()", namespaces=NS),
            "pictures": image_hashes,
            "charts": charts,
            "connections": [dict(x.attrib) for x in shape.findall(".//a:stCxn", NS)
                            + shape.findall(".//a:endCxn", NS)],
        }
    notes = next(x["part"] for x in rr.values() if x["type"] == "notesSlide")
    return {
        "visible": root.get("show", "1"),
        "shapes": shapes,
        "notes": xml(z, notes).xpath(".//a:t/text()", namespaces=NS),
    }


def main():
    parser = ArgumentParser()
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--require-markers", action="store_true")
    args = parser.parse_args()
    comparisons, issues = [], []
    with ZipFile(args.before) as before, ZipFile(args.after) as after:
        bs, aa = slides(before), slides(after)
        assert len(bs) == len(aa) == 32
        for index, (bp, ap) in enumerate(zip(bs, aa), 1):
            b, a = signature(before, bp), signature(after, ap)
            auto_named = []
            for key, item in b["shapes"].items():
                if item["named"] is None and key in a["shapes"]:
                    auto_named.append(key)
                    a["shapes"][key]["named"] = None
            equal = b == a
            if not equal:
                issues.append({"page": index, "differentShapeIds": [key for key in set(b["shapes"]) | set(a["shapes"])
                              if b["shapes"].get(key) != a["shapes"].get(key)],
                               "notesEqual": b["notes"] == a["notes"]})
            comparisons.append({"page": index, "equal": equal, "powerPointAutoNamedObjectIds": auto_named,
                                "counts": dict(Counter(x["kind"] for x in a["shapes"].values()))})
        if args.require_markers:
            root = xml(after, aa[23]); rr = rels(after, aa[23]); chart = root.find(".//c:chart", NS)
            chart = xml(after, rr[chart.get("{" + NS["r"] + "}id")]["part"])
            for series in chart.findall(".//c:scatterChart/c:ser", NS):
                for point in series.findall("c:dPt", NS):
                    idx = int(point.find("c:idx", NS).get("val"))
                    color = "9475AA" if idx == 0 else "173C31"
                    marker = point.find("c:marker", NS)
                    assert marker is not None, "Per-point marker required for native PowerPoint"
                    for path in ["c:spPr/a:solidFill/a:srgbClr", "c:spPr/a:ln/a:solidFill/a:srgbClr"]:
                        assert marker.find(path, NS).get("val") == color
    report = {
        "schemaVersion": "leaflab.botanical-native-semantic-custody.v1",
        "before": str(args.before), "beforeSha256": sha256(args.before.read_bytes()).hexdigest(),
        "after": str(args.after), "afterSha256": sha256(args.after.read_bytes()).hexdigest(),
        "comparisons": comparisons, "issues": issues, "all32ContentExact": not issues,
        "scope": "Native semantic custody only; actual PowerPoint reopen/render is verified separately by Main.",
    }
    if args.report:
        with args.report.open("x") as f:
            json.dump(report, f, indent=2)
            f.write("\n")
    print(json.dumps(report, indent=2))
    assert not issues, "PowerPoint normalization changed retained content"


if __name__ == "__main__":
    main()
