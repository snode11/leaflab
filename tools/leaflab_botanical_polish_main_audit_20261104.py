"""Independent read-only audit of the final content-led 32-slide refinement."""
import hashlib
import json
import io
from pathlib import Path
import sys

from lxml import etree as E
from PIL import Image
from leaflab_botanical_package_20261103 import NS, load, ordered_parts, related, relpath, resolve_target, xml

SOURCE = Path('/Users/virayatta/Downloads/LeafLab_Botanical_Editorial_32_Slides_2026-11-03.pptx')
SOURCE_SHA = '6fc06532688e6a648fddceccdac26414ce34c5cf304c449fe4ec2faea317718b'
BUILD = Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8')
CHANGED = {1, 4, 5, 6, 13, 14, 15, 24, 30, 32}
TABLE_PAGES = {18, 19, 20, 21, 24, 26, 29, 31}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def note_text(raw):
    root = xml(raw)
    bodies = root.xpath('.//p:sp[p:nvSpPr/p:nvPr/p:ph[@type="body"]]/p:txBody', namespaces=NS)
    assert len(bodies) == 1
    return '\n'.join(''.join(p.xpath('.//a:t/text()', namespaces=NS)) for p in bodies[0].findall('a:p', NS))


def spoken_prefix(text):
    return text.split('Sources (not spoken):', 1)[0].strip()


def table_cells(root):
    return [[[''.join(cell.xpath('.//a:t/text()', namespaces=NS)) for cell in row.findall('a:tc', NS)]
             for row in table.findall('a:tr', NS)] for table in root.findall('.//a:tbl', NS)]


def pictures(parts, owner):
    relationships = {r.get('Id'): resolve_target(owner, r.get('Target'))
                     for r in xml(parts[relpath(owner)]) if r.get('TargetMode') != 'External'}
    result = []
    for picture in xml(parts[owner]).findall('.//p:pic', NS):
        blip = picture.find('p:blipFill/a:blip', NS)
        meta = picture.find('p:nvPicPr/p:cNvPr', NS)
        target = relationships[blip.get('{' + NS['r'] + '}embed')]
        size = picture.find('p:spPr/a:xfrm/a:ext', NS)
        crop = picture.find('p:blipFill/a:srcRect', NS)
        result.append({'name': meta.get('name', ''), 'sha256': sha(parts[target]), 'part': target,
            'frame': [int(size.get('cx')), int(size.get('cy'))],
            'crop': [int(crop.get(key, '0')) if crop is not None else 0 for key in ['l', 't', 'r', 'b']]})
    return result


def main():
    candidate_path = Path(sys.argv[1])
    assert candidate_path != SOURCE
    assert sha(SOURCE.read_bytes()) == SOURCE_SHA
    source, candidate = load(SOURCE), load(candidate_path)
    original_pages, candidate_pages = ordered_parts(source), ordered_parts(candidate)
    assert len(original_pages) == len(candidate_pages) == 32
    size = xml(candidate['ppt/presentation.xml']).find('p:sldSz', NS)
    assert [int(size.get(key)) for key in ['cx', 'cy']] == [12192000, 6858000]
    protected = [name for name in source if name.startswith((
        'ppt/slideMasters/', 'ppt/slideLayouts/', 'ppt/theme/', 'ppt/embeddings/', 'ppt/charts/', 'ppt/slides/charts/'))]
    for name in protected:
        assert candidate.get(name) == source[name], ('Protected source part changed', name)
    assets = json.loads((BUILD / 'selected-assets.json').read_text())
    inputs = json.loads((BUILD / 'teaching-inputs.json').read_text())
    cover = json.loads((BUILD / 'cover-photo.json').read_text())
    closing = json.loads((BUILD / 'selected-test-example.json').read_text())
    demo = json.loads((BUILD / 'demo-input-pair.json').read_text())
    new_image_hashes = {row['sha256'] for row in assets['photos']} | {row['sha256'] for row in inputs['views']}
    new_image_hashes |= {cover['sha256'], closing['sha256']} | {row['inputSha256'] for row in demo['records']}
    allowed_image_hashes = new_image_hashes | {pic['sha256'] for owner in original_pages for pic in pictures(source, owner)}
    rejected_art = assets['decoration']['sha256']
    assert rejected_art not in {sha(raw) for raw in candidate.values()}, 'Rejected generated artwork entered the package'
    pages = []
    chart_pages = []
    for number, (before_part, after_part) in enumerate(zip(original_pages, candidate_pages), 1):
        before, after = xml(source[before_part]), xml(candidate[after_part])
        assert after.get('show', '1') not in ('0', 'false')
        identifiers = after.xpath('.//p:cNvPr/@id', namespaces=NS)
        assert len(identifiers) == len(set(identifiers)), ('Duplicate object id', number)
        if number not in CHANGED:
            assert source[before_part] == candidate[after_part], ('Unintended slide change', number)
            assert source[relpath(before_part)] == candidate[relpath(after_part)], ('Unintended slide relationships', number)
        assert related(source, before_part, 'slideLayout') == related(candidate, after_part, 'slideLayout')
        note_before = source[related(source, before_part, 'notesSlide')]
        note_after = candidate[related(candidate, after_part, 'notesSlide')]
        assert spoken_prefix(note_text(note_before)) == spoken_prefix(note_text(note_after)), ('Spoken/operator script changed', number)
        if number not in CHANGED:
            assert note_before == note_after, ('Untouched notes changed', number)
        if number in TABLE_PAGES:
            assert table_cells(before) == table_cells(after), ('Table values changed', number)
        ids = set(identifiers)
        connectors = []
        for connector in after.findall('.//p:cxnSp', NS):
            starts = connector.findall('.//a:stCxn', NS)
            ends = connector.findall('.//a:endCxn', NS)
            assert len(starts) == len(ends) == 1, ('Unbound connector', number)
            assert starts[0].get('id') in ids and ends[0].get('id') in ids, ('Dangling connector', number)
            connectors.append([starts[0].get('id'), ends[0].get('id')])
        photo_rows = pictures(candidate, after_part)
        assert all(photo['sha256'] in allowed_image_hashes for photo in photo_rows), ('Unbound image', number, photo_rows)
        for photo in photo_rows:
            if photo['sha256'] not in new_image_hashes:
                continue
            assert photo['crop'] == [0, 0, 0, 0], ('Saved/new image was additionally cropped', number, photo)
            with Image.open(io.BytesIO(candidate[photo['part']])) as image:
                width, height = image.size
            assert abs((photo['frame'][0] / photo['frame'][1]) / (width / height) - 1) < .005, (
                'Photo/capture stretched instead of preserving aspect', number, photo, [width, height])
        text = '\n'.join(after.xpath('.//a:t/text()', namespaces=NS))
        charts = len(after.findall('.//c:chart', NS))
        if charts:
            chart_pages.append(number)
        pages.append({'page': number, 'slidePart': after_part, 'changed': number in CHANGED,
            'spokenScriptUnchanged': True, 'originalNotePartExact': note_before == note_after,
            'shapes': len(after.findall('.//p:sp', NS)), 'tables': len(after.findall('.//a:tbl', NS)),
            'charts': charts, 'connectors': connectors, 'photos': photo_rows, 'visibleText': text})
    assert sum(page['tables'] for page in pages) == 8
    assert chart_pages == [24, 25, 28] and sum(page['charts'] for page in pages) == 3
    result_text = pages[22]['visibleText']
    for token in ['86.82%', '91.21%', '+4.40', '98.75%', '3.6805', '5.1030', '6,149', '102', '3']:
        assert token in result_text, ('Missing result qualification', token)
    expected = {
        1: {cover['sha256']}, 4: {inputs['source']['sha256']} | {row['sha256'] for row in inputs['views']},
        5: {inputs['source']['sha256'], inputs['views'][1]['sha256']},
        6: {row['sha256'] for row in inputs['views']}, 13: {row['sha256'] for row in inputs['views']},
        14: {row['sha256'] for row in inputs['views']}, 15: {inputs['views'][3]['sha256']},
        30: {row['inputSha256'] for row in demo['records']}, 32: {closing['sha256']},
    }
    for number, hashes in expected.items():
        observed = {photo['sha256'] for photo in pages[number - 1]['photos']}
        assert hashes <= observed, ('Expected exact photo/capture missing', number, hashes - observed)
    for token in ['0.5009', '0.9296']:
        assert token in pages[29]['visibleText'], ('Missing exact selected-input score', token)
    print(json.dumps({'candidate': str(candidate_path), 'sha256': sha(candidate_path.read_bytes()),
        'bytes': candidate_path.stat().st_size, 'sourceUnchanged': True, 'slides': 32, 'hidden': 0,
        'changedPages': sorted(CHANGED), 'nativeTables': 8, 'nativeCharts': 3,
        'existingChartWorkbookMasterPartsExact': len(protected), 'spokenScriptsUnchanged': 32,
        'rejectedGeneratedArtAbsent': True, 'pages': pages}, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
