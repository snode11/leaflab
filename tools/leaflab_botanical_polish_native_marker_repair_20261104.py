"""One-part, style-only repair of page24 after Main's native normalization.

The source was already authored with ArtifactTool. Re-exporting would discard
PowerPoint's verified normalization. This successor adds explicit point markers
and neutralizes their non-marker line properties without touching other parts.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import posixpath
from zipfile import ZipFile

from lxml import etree as E

BUILD = Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8')
BASE = BUILD / 'native-powerpoint.l84oZ7/LeafLab_Repaired_Diagnostic_v6.pptx'
BASE_SHA = 'f29739e195f585e3b05d1c98444ad8f0ae66cb5916daa3d8a1f2d60bb17fb803'
OUTPUT = BUILD / 'polish-v7.native-marker-patched.pptx'
PROOF = BUILD / 'polish-v7-one-part-diff.json'
NS = {'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
      'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
      'c': 'http://schemas.openxmlformats.org/drawingml/2006/chart',
      'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}


def resolve_chart(z):
    def relationships(owner):
        relpath = posixpath.join(posixpath.dirname(owner), '_rels', posixpath.basename(owner) + '.rels')
        return {r.get('Id'): posixpath.normpath(posixpath.join(posixpath.dirname(owner), r.get('Target')))
                for r in E.fromstring(z.read(relpath)) if r.get('TargetMode') != 'External'}
    ids = E.fromstring(z.read('ppt/presentation.xml')).findall('p:sldIdLst/p:sldId', NS)
    assert len(ids) == 32
    slide = relationships('ppt/presentation.xml')[ids[23].get('{' + NS['r'] + '}id')]
    ref = E.fromstring(z.read(slide)).find('.//c:chart', NS)
    return relationships(slide)[ref.get('{' + NS['r'] + '}id')]


def repair_markers(chart_bytes):
    root = E.fromstring(chart_bytes)
    series_list = root.findall('.//c:scatterChart/c:ser', NS)
    assert [s.findtext('c:tx/c:v', namespaces=NS) for s in series_list] == ['Seed 17', 'Seed 29', 'Seed 43']
    points_repaired = []
    for series in series_list:
        # These line styles already survived native save correctly. Keep them.
        assert series.find('c:spPr/a:ln/a:solidFill/a:srgbClr', NS).get('val') == 'B5BDB4'
        points = series.findall('c:dPt', NS)
        assert [p.find('c:idx', NS).get('val') for p in points] == ['0', '1']
        for point in points:
            assert point.find('c:marker', NS) is None, 'Unexpected base: marker already exists'
            idx = int(point.find('c:idx', NS).get('val'))
            color = ['9475AA', '173C31'][idx]
            marker = E.Element('{' + NS['c'] + '}marker')
            E.SubElement(marker, '{' + NS['c'] + '}symbol', val='circle')
            E.SubElement(marker, '{' + NS['c'] + '}size', val='11')
            style = E.SubElement(marker, '{' + NS['c'] + '}spPr')
            fill = E.SubElement(style, '{' + NS['a'] + '}solidFill')
            E.SubElement(fill, '{' + NS['a'] + '}srgbClr', val=color)
            point_line = point.find('c:spPr/a:ln', NS)
            assert point_line is not None
            marker_line = deepcopy(point_line)
            marker_line.find('a:solidFill/a:srgbClr', NS).set('val', color)
            style.append(marker_line)
            # CT_DPt requires marker after idx/invertIfNegative, before bubble3D.
            before = next((i for i, child in enumerate(point)
                           if E.QName(child).localname not in ('idx', 'invertIfNegative')), len(point))
            point.insert(before, marker)
            # Keep the pair's connecting segment neutral, independently of marker.
            point_line.find('a:solidFill/a:srgbClr', NS).set('val', 'B5BDB4')
            points_repaired.append({'series': series.findtext('c:tx/c:v', namespaces=NS),
                                    'index': idx, 'symbol': 'circle', 'size': 11,
                                    'fill': color, 'outline': color, 'pairedLine': 'B5BDB4'})
    return E.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True), points_repaired


def main():
    assert sha256(BASE.read_bytes()).hexdigest() == BASE_SHA, 'Normalized base differs from Main-approved hash'
    assert not OUTPUT.exists() and not PROOF.exists(), 'Repair is additive; choose a new revision instead of replacing files'
    with ZipFile(BASE) as before:
        part = resolve_chart(before)
        patched, points = repair_markers(before.read(part))
        with ZipFile(OUTPUT, 'x') as after:
            after.comment = before.comment
            for info in before.infolist():
                after.writestr(info, patched if info.filename == part else before.read(info.filename))
    with ZipFile(BASE) as before, ZipFile(OUTPUT) as after:
        assert before.namelist() == after.namelist()
        changed = [name for name in before.namelist() if before.read(name) != after.read(name)]
        assert changed == [part], changed
        receipt = {'schemaVersion': 'leaflab.botanical-native-marker-one-part-diff.v1',
                   'base': str(BASE), 'baseSha256': BASE_SHA,
                   'candidate': str(OUTPUT), 'candidateSha256': sha256(OUTPUT.read_bytes()).hexdigest(),
                   'chartOwnerPage': 24, 'changedParts': changed,
                   'unchangedPartCount': len(before.namelist()) - 1,
                   'allOtherUncompressedPartBytesExact': True,
                   'partSha256Before': sha256(before.read(part)).hexdigest(),
                   'partSha256After': sha256(after.read(part)).hexdigest(),
                   'markers': points,
                   'scope': 'Six explicit point markers and six neutral point-line color properties only; existing series lines remain grey. No data, axis, order, layout, slide, note, photo or workbook edits.'}
    assert sha256(BASE.read_bytes()).hexdigest() == BASE_SHA
    with PROOF.open('x') as f:
        json.dump(receipt, f, indent=2)
        f.write('\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
