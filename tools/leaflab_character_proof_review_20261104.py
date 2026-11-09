"""Read-only, independent custody and editability audit for the four-page proof."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from lxml import etree as E
from leaflab_botanical_package_20261103 import (
    NS, load, xml, ordered_parts, related, relpath, resolve_target, body_digest,
)

SOURCE = Path('/Users/virayatta/Downloads/LeafLab_Botanical_Editorial_32_Slides_2026-11-03.pptx')
SOURCE_SHA = '6fc06532688e6a648fddceccdac26414ce34c5cf304c449fe4ec2faea317718b'
PACK = Path('/tmp/leaflab-botanical-review.SORR41/LeafLab_Botanical_Editorial_Proof_Pack')
PAGES = [1, 14, 23, 32]


def audit(path):
    assert sha256(SOURCE.read_bytes()).hexdigest() == SOURCE_SHA, 'Source changed'
    source, candidate = load(SOURCE), load(path)
    old_parts, new_parts = ordered_parts(source), ordered_parts(candidate)
    assert len(new_parts) == 4, 'Proof must contain four pages'
    size = xml(candidate['ppt/presentation.xml']).find('p:sldSz', NS)
    assert [int(size.get(k)) for k in ['cx', 'cy']] == [12192000, 6858000]
    assets = {sha256(p.read_bytes()).hexdigest(): p.name
              for p in (PACK / 'Assets/Authentic').iterdir() if p.is_file()}
    rows = []
    for index, (original_page, part) in enumerate(zip(PAGES, new_parts), 1):
        slide = xml(candidate[part])
        assert slide.get('show', '1') not in ('0', 'false'), index
        ids = slide.xpath('.//p:cNvPr/@id', namespaces=NS)
        assert len(ids) == len(set(ids)), ('duplicate native ids', index)
        old_note = related(source, old_parts[original_page - 1], 'notesSlide')
        new_note = related(candidate, part, 'notesSlide')
        assert body_digest(source[old_note]) == body_digest(candidate[new_note]), ('note body changed', original_page)
        relationships = {r.get('Id'): resolve_target(part, r.get('Target'))
                         for r in xml(candidate[relpath(part)]) if r.get('TargetMode') != 'External'}
        pictures = []
        for picture in slide.findall('.//p:pic', NS):
            name = picture.find('p:nvPicPr/p:cNvPr', NS).get('name')
            image_id = picture.find('.//a:blip', NS).get('{' + NS['r'] + '}embed')
            digest = sha256(candidate[relationships[image_id]]).hexdigest()
            assert digest in assets, ('Unrecognized picture bytes', index, name)
            pictures.append({'name': name, 'authentic_asset': assets[digest], 'sha256': digest})
        names = {p.get('id'): p.get('name') for p in slide.findall('.//p:cNvPr', NS)}
        connectors = []
        for c in slide.findall('.//p:cxnSp', NS):
            start = c.find('.//a:stCxn', NS)
            end = c.find('.//a:endCxn', NS)
            assert start is not None and end is not None, ('Unanchored connector', index)
            assert start.get('id') in names and end.get('id') in names, ('Broken connector endpoint', index)
            connectors.append({'from': names[start.get('id')], 'to': names[end.get('id')]})
        texts = slide.xpath('.//a:t/text()', namespaces=NS)
        assert len(texts) >= 4, ('Slide appears flattened', index)
        rows.append({'proof_page': index, 'source_page': original_page,
                     'native_shapes': len(slide.findall('.//p:sp', NS)),
                     'native_charts': len(slide.findall('.//c:chart', NS)),
                     'native_tables': len(slide.findall('.//a:tbl', NS)),
                     'notes_unchanged': True, 'connectors': connectors,
                     'pictures': pictures, 'visible_text': '\n'.join(texts)})
    result = rows[2]['visible_text']
    for value in ['86.82', '91.21', '+4.40', '3.6805', '5.1030', '98.75', '6,149', '102']:
        assert value in result, ('Missing exact result/scope', value)
    assert rows[1]['connectors'], 'Method needs actual anchored relationships'
    assert rows[0]['pictures'] and rows[3]['pictures'], 'Photographic opening and closing missing'
    return {'candidate': str(path), 'sha256': sha256(path.read_bytes()).hexdigest(),
            'bytes': path.stat().st_size, 'source_unchanged': True, 'source_sha256': SOURCE_SHA,
            'canvas_emu': [12192000, 6858000], 'visible_slides': 4, 'hidden_slides': 0, 'pages': rows}


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Usage: leaflab_character_proof_review_20261104.py candidate.pptx')
    print(json.dumps(audit(Path(sys.argv[1]).resolve()), indent=2))
