"""Restore original numeric-cache spelling only when binary64 and cells agree."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import posixpath
import re
from zipfile import ZipFile

from lxml import etree as E

BUILD = Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8')
BASE = BUILD / 'output/LeafLab_Botanical_Refined_32_Slides_2026-11-04_v7.pptx'
BASE_SHA = '2dfa26249817e810a1299e38fc35ed7442d8238b484156396c4aed447f83bfd2'
REFERENCE = BUILD / 'output/LeafLab_Botanical_Refined_32_Slides_2026-11-04_v6.pptx'
REFERENCE_SHA = '45bcf87954d7b6a8c189cef762acaf33c88650451da380a4863aec6896c1c3a7'
OUTPUT = BUILD / 'polish-v8.native-cache-patched.pptx'
PROOF = BUILD / 'polish-v8-cache-token-diff.json'
NS = {'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
      'c': 'http://schemas.openxmlformats.org/drawingml/2006/chart',
      'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
      's': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}


def relationships(z, owner):
    part = posixpath.join(posixpath.dirname(owner), '_rels', posixpath.basename(owner) + '.rels')
    return {r.get('Id'): posixpath.normpath(posixpath.join(posixpath.dirname(owner), r.get('Target')))
            for r in E.fromstring(z.read(part)) if r.get('TargetMode') != 'External'}


def chart28(z):
    ids = E.fromstring(z.read('ppt/presentation.xml')).findall('p:sldIdLst/p:sldId', NS)
    assert len(ids) == 32
    slide = relationships(z, 'ppt/presentation.xml')[ids[27].get('{' + NS['r'] + '}id')]
    ref = E.fromstring(z.read(slide)).find('.//c:chart', NS)
    part = relationships(z, slide)[ref.get('{' + NS['r'] + '}id')]
    return part, E.fromstring(z.read(part))


def original_cell_value(workbook, formula, point_index):
    match = re.fullmatch(r"'([^']+)'!\$([A-Z])\$(\d+):\$([A-Z])\$(\d+)", formula)
    assert match, 'Unexpected range syntax; do not guess worksheet lineage'
    title, first_col, first_row, last_col, last_row = match.groups()
    addresses = [f'{chr(col)}{row}' for row in range(int(first_row), int(last_row) + 1)
                 for col in range(ord(first_col), ord(last_col) + 1)]
    address = addresses[point_index]
    sheets = E.fromstring(workbook.read('xl/workbook.xml')).findall('s:sheets/s:sheet', NS)
    sheet = next(x for x in sheets if x.get('name') == title)
    part = relationships(workbook, 'xl/workbook.xml')[sheet.get('{' + NS['r'] + '}id')]
    cell = E.fromstring(workbook.read(part)).find(f'.//s:c[@r="{address}"]', NS)
    assert cell is not None and cell.get('t', 'n') == 'n'
    return address, cell.findtext('s:v', namespaces=NS)


def main():
    assert sha256(BASE.read_bytes()).hexdigest() == BASE_SHA
    assert sha256(REFERENCE.read_bytes()).hexdigest() == REFERENCE_SHA
    assert not OUTPUT.exists() and not PROOF.exists(), 'No artifact replacement permitted'
    with ZipFile(BASE) as base, ZipFile(REFERENCE) as reference:
        part, root = chart28(base)
        _, source = chart28(reference)
        before_nodes = root.findall('.//c:numCache/c:pt/c:v', NS)
        source_nodes = source.findall('.//c:numCache/c:pt/c:v', NS)
        assert len(before_nodes) == len(source_nodes) == 18
        workbook_part = relationships(base, part)[root.find('c:externalData', NS).get('{' + NS['r'] + '}id')]
        changes = []
        with ZipFile(BytesIO(base.read(workbook_part))) as workbook:
            for ordinal, (current, original) in enumerate(zip(before_nodes, source_nodes)):
                if current.text == original.text:
                    continue
                cache = current.getparent().getparent()
                ref = cache.getparent()
                assert E.QName(ref).localname == 'numRef'
                formula = ref.findtext('c:f', namespaces=NS)
                source_formula = original.getparent().getparent().getparent().findtext('c:f', namespaces=NS)
                assert formula == source_formula
                point_index = int(current.getparent().get('idx'))
                cell, worksheet = original_cell_value(workbook, formula, point_index)
                assert current.text == '-6.9199999999999998E-2'
                assert original.text == worksheet == '-0.0692'
                assert float(current.text).hex() == float(original.text).hex() == float(worksheet).hex()
                changes.append({'cacheOrdinal': ordinal, 'xpath': root.getroottree().getpath(current),
                                'formula': formula, 'worksheetCell': cell,
                                'oldToken': current.text, 'newToken': original.text,
                                'worksheetToken': worksheet, 'binary64Hex': float(current.text).hex()})
        assert [item['cacheOrdinal'] for item in changes] == [4, 8, 9]
        old, new = b'<c:v>-6.9199999999999998E-2</c:v>', b'<c:v>-0.0692</c:v>'
        original_bytes = base.read(part)
        assert original_bytes.count(old) == len(changes) == 3
        patched = original_bytes.replace(old, new)
        assert E.fromstring(patched).xpath('.//c:numCache/c:pt/c:v/text()', namespaces=NS) == [node.text for node in source_nodes]
        with ZipFile(OUTPUT, 'x') as after:
            after.comment = base.comment
            for info in base.infolist():
                after.writestr(info, patched if info.filename == part else base.read(info.filename))
    with ZipFile(BASE) as base, ZipFile(OUTPUT) as after:
        assert base.namelist() == after.namelist()
        changed_parts = [p for p in base.namelist() if base.read(p) != after.read(p)]
        assert changed_parts == [part]
        receipt = {'schemaVersion': 'leaflab.botanical-native-cache-token-diff.v1',
                   'base': str(BASE), 'baseSha256': BASE_SHA,
                   'reference': str(REFERENCE), 'referenceSha256': REFERENCE_SHA,
                   'candidate': str(OUTPUT), 'candidateSha256': sha256(OUTPUT.read_bytes()).hexdigest(),
                   'changedParts': changed_parts, 'unchangedPartCount': len(base.namelist()) - 1,
                   'allOtherUncompressedPartBytesExact': True,
                   'chartBytesDifferOnlyByThreeExactTokenReplacements': True,
                   'changes': changes,
                   'scope': 'Restore the original v6 and worksheet spelling of three numerically identical binary64 values. No rounding, tolerance, data, formula, axis, style, geometry or workbook mutation.'}
    assert sha256(BASE.read_bytes()).hexdigest() == BASE_SHA
    assert sha256(REFERENCE.read_bytes()).hexdigest() == REFERENCE_SHA
    with PROOF.open('x') as f:
        json.dump(receipt, f, indent=2); f.write('\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
