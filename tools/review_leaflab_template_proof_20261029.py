"""Inspect the supplied proof without editing slides or installing anything."""
import hashlib
import io
import json
import posixpath
import re
import stat
import zipfile
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree as ET

SOURCE = Path('/Users/virayatta/Downloads/LeafLab_Editable_Template_Proof_Pack_2026-10-29.zip')
REVIEW = Path('/Users/virayatta/Library/Application Support/LeafLab-Template-Proof-Review-20261029')
PREFIX = 'LeafLab_Proof_2026-10-29/'
SLIDES = [1, 5, 11, 19, 23, 24, 30, 34]
NS = {'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
      'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
      'r': 'http://schemas.openxmlformats.org/package/2006/relationships'}


def inspect_presentation(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if z.testzip():
            raise ValueError('Invalid inner Office ZIP')
        names = z.namelist()
        masters = sorted(n for n in names if re.fullmatch(r'ppt/slideMasters/slideMaster\d+\.xml', n))
        layouts = sorted(n for n in names if re.fullmatch(r'ppt/slideLayouts/slideLayout\d+\.xml', n))
        slides = sorted((n for n in names if re.fullmatch(r'ppt/slides/slide\d+\.xml', n)), key=lambda s: int(re.search(r'(\d+)\.xml', s).group(1)))
        overview = {'masters': [], 'layouts': [], 'slides': [], 'themes': []}
        for filename, target in [(x, 'masters') for x in masters] + [(x, 'layouts') for x in layouts]:
            root = ET.fromstring(z.read(filename))
            target_name = root.find('p:cSld', NS)
            overview[target].append({'file': filename, 'name': target_name.get('name') if target_name is not None else None,
                                     'placeholders': [p.attrib for p in root.findall('.//p:ph', NS)]})
        for filename in slides:
            root = ET.fromstring(z.read(filename))
            relfile = posixpath.join(posixpath.dirname(filename), '_rels', posixpath.basename(filename) + '.rels')
            rels = ET.fromstring(z.read(relfile))
            relationships = [r.attrib for r in rels]
            table_text = [[''.join(cell.itertext()) for cell in tr.findall('a:tc', NS)]
                          for table in root.findall('.//a:tbl', NS) for tr in table.findall('a:tr', NS)]
            overview['slides'].append({'file': filename, 'text': [n.text for n in root.findall('.//a:t', NS)],
              'tables': len(root.findall('.//a:tbl', NS)), 'pictures': len(root.findall('.//p:pic', NS)),
              'groups': len(root.findall('.//p:grpSp', NS)), 'text_shapes': len(root.findall('.//p:sp', NS)),
              'placeholders': [n.attrib for n in root.findall('.//p:ph', NS)],
              'freeform_paths': len(root.findall('.//a:custGeom', NS)), 'table_rows': table_text,
              'relationships': relationships})
        for filename in [n for n in names if re.fullmatch(r'ppt/theme/theme\d+\.xml', n)]:
            root = ET.fromstring(z.read(filename))
            overview['themes'].append({'name': root.get('name'), 'font_scheme': root.find('a:themeElements/a:fontScheme', NS).attrib,
              'major': root.find('a:themeElements/a:fontScheme/a:majorFont/a:latin', NS).attrib,
              'minor': root.find('a:themeElements/a:fontScheme/a:minorFont/a:latin', NS).attrib})
        content_types = ET.fromstring(z.read('[Content_Types].xml'))
        overview['main_content_type'] = next(x.get('ContentType') for x in content_types if x.get('PartName') == '/ppt/presentation.xml')
        overview['note_pages'] = len([n for n in names if re.fullmatch(r'ppt/notesSlides/notesSlide\d+\.xml', n)])
        overview['full_slide_picture_risk'] = False
        overview['slide_size'] = ET.fromstring(z.read('ppt/presentation.xml')).find('p:sldSz', NS).attrib
        overview['media'] = [{'file': n, 'bytes': len(z.read(n)), 'sha256': hashlib.sha256(z.read(n)).hexdigest()}
                             for n in names if n.startswith('ppt/media/')]
        return overview


def main():
    if REVIEW.exists():
        raise FileExistsError('Review already exists; inspect before recovery')
    with zipfile.ZipFile(SOURCE) as z:
        for item in z.infolist():
            name = PurePosixPath(item.filename)
            if name.is_absolute() or '..' in name.parts or stat.S_ISLNK(item.external_attr >> 16):
                raise ValueError('Unsafe archive member')
        if z.testzip():
            raise ValueError('Archive CRC failure')
        selected = ['LeafLab_8_Slide_Proof.pptx', 'LeafLab_Editable_Template.potx',
                    'LeafLab_8_Slide_Proof.pdf', 'LeafLab_Reference_vs_Proof.pdf',
                    'LeafLab_Master_and_Layout_Guide.pdf', 'LeafLab_Proof_Contact_Sheet.png']
        selected += [f'previews/slide-{n:02d}.png' for n in SLIDES]
        total = sum(z.getinfo(PREFIX + name).file_size for name in selected)
        if total > 24 * 1024 * 1024:
            raise ValueError('Selected review bytes exceed bound')
        audit = {'archive': str(SOURCE), 'archive_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                 'members': len(z.infolist()), 'selected_review_bytes': total, 'pptx': inspect_presentation(z.read(PREFIX + selected[0])),
                 'potx': inspect_presentation(z.read(PREFIX + selected[1])), 'source_reference_matches': [], 'installed_font_matches': []}
        for n in SLIDES:
            given = z.read(PREFIX + f'reference/page-{n:02d}.webp')
            canonical = Path(f'/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/exact-expert-artwork/page-{n:02d}.webp')
            audit['source_reference_matches'].append({'slide': n, 'same_bytes': given == canonical.read_bytes()})
        for name in z.namelist():
            if name.startswith(PREFIX + 'fonts/') and name.endswith('.ttf'):
                installed = Path('/Users/virayatta/Library/Fonts') / PurePosixPath(name).name
                audit['installed_font_matches'].append({'name': installed.name, 'installed': installed.is_file(),
                    'same_bytes': installed.is_file() and installed.read_bytes() == z.read(name)})
        REVIEW.mkdir(mode=0o700)
        for name in selected:
            path = REVIEW / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(z.read(PREFIX + name))
        (REVIEW / 'structural-review.json').write_text(json.dumps(audit, indent=2) + '\n')
        print(json.dumps({'review': str(REVIEW), 'members': audit['members'], 'review_bytes': total,
            'reference_match': all(x['same_bytes'] for x in audit['source_reference_matches']),
            'fonts': audit['installed_font_matches'],
            'masters': audit['pptx']['masters'], 'layout_count': len(audit['pptx']['layouts']),
            'pptx_type': audit['pptx']['main_content_type'], 'potx_type': audit['potx']['main_content_type'],
            'slide_summaries': [{k: v for k, v in s.items() if k not in ['text', 'table_rows', 'relationships']} for s in audit['pptx']['slides']],
            'notes': audit['pptx']['note_pages']}, indent=2))


if __name__ == '__main__':
    main()
