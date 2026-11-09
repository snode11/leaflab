from copy import copy
import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
TEXT_NODE = re.compile(rb'<a:t(?:\s[^>]*)?>.*?</a:t>', re.S)
CITATION = 'Sources (not spoken):'


def text_value(node):
    return ET.fromstring(b'<r xmlns:a="' + A.encode() + b'">' + node + b'</r>')[0].text or ''


def note_text(payload):
    paragraphs = []
    for paragraph in ET.fromstring(payload).iter('{' + A + '}p'):
        text = ''.join((element.text or '') if element.tag == '{' + A + '}t' else '\n'
                       for element in paragraph.iter()
                       if element.tag in {'{' + A + '}t', '{' + A + '}br'})
        if text:
            paragraphs.append(text)
    return '\n'.join(paragraphs)


def citation_tail(text):
    if CITATION not in text:
        raise ValueError('Missing original citation tail')
    return text[text.index(CITATION):]


def normalize(text):
    return ' '.join(text.split())


def preserve(source_path, authored_path, output_path, manifest, expected_sha):
    source_path, authored_path, output_path = map(Path, (source_path, authored_path, output_path))
    if output_path.exists() or output_path.resolve() in {source_path.resolve(), authored_path.resolve()}:
        raise ValueError('Use a new private destination')
    if hashlib.sha256(source_path.read_bytes()).hexdigest() != expected_sha:
        raise ValueError('Source SHA does not match the accepted deck')
    edits = manifest['edits']
    notes = {int(number): text for number, text in manifest['notes'].items()}
    visible = sorted({edit['slide'] for edit in edits})
    if 41 in visible or 41 in notes:
        raise ValueError('Demo slide 41 and its notes must remain unchanged')
    if not all(1 <= number <= 44 for number in visible + list(notes)):
        raise ValueError('Only the 44 main slides are in scope')

    with ZipFile(source_path) as source, ZipFile(authored_path) as authored:
        expected_slides = {f'ppt/slides/slide{n}.xml' for n in range(1, 45)}
        actual_slides = {name for name in source.namelist() if re.fullmatch(r'ppt/slides/slide\d+\.xml', name)}
        if expected_slides != actual_slides:
            raise ValueError('Expected exactly 44 source slide parts')
        replacements = {}
        for number in visible:
            name = f'ppt/slides/slide{number}.xml'
            original, exported = source.read(name), authored.read(name)
            substitutions = []
            for edit in (entry for entry in edits if entry['slide'] == number):
                old = [match for match in TEXT_NODE.finditer(original) if text_value(match.group()) == edit['old']]
                new = [match for match in TEXT_NODE.finditer(exported) if text_value(match.group()) == edit['new']]
                if len(old) != 1:
                    raise ValueError(f'Slide {number}: expected one source text node')
                if len(new) != 1:
                    raise ValueError(f'Slide {number}: expected one authored text node')
                substitutions.append((old[0].start(), old[0].end(), new[0].group()))
            # Only text nodes authored through the public API enter the original
            # XML. Exporter changes to drawing geometry or styles are excluded.
            updated = original
            for start, end, new_node in sorted(substitutions, reverse=True):
                updated = updated[:start] + new_node + updated[end:]
            replacements[name] = updated

        for number, expected_text in notes.items():
            name = f'ppt/notesSlides/notesSlide{number}.xml'
            payload = authored.read(name)
            if re.search(rb'\br:(?:id|embed|link)\s*=', payload):
                raise ValueError(f'Note {number}: new relationship reference')
            source_text, final_text = note_text(source.read(name)), note_text(payload)
            if citation_tail(final_text) != citation_tail(source_text):
                raise ValueError(f'Note {number}: citation tail changed')
            if normalize(final_text) != normalize(expected_text):
                raise ValueError(f'Note {number}: narration differs from the reviewed manifest')
            replacements[name] = payload

        with ZipFile(output_path, 'x') as output:
            for entry in source.infolist():
                output.writestr(copy(entry), replacements.get(entry.filename, source.read(entry.filename)))
        with ZipFile(output_path) as output:
            assert source.namelist() == output.namelist()
            changed_parts = [name for name in source.namelist() if source.read(name) != output.read(name)]
            assert set(changed_parts) == set(replacements)
            for name in source.namelist():
                assert output.read(name) == replacements.get(name, source.read(name)), name
            for number in range(1, 45):
                name = f'ppt/notesSlides/notesSlide{number}.xml'
                assert citation_tail(note_text(output.read(name))) == citation_tail(note_text(source.read(name)))
            protected_counts = {
                'mediaParts': sum(name.startswith('ppt/media/') for name in source.namelist()),
                'chartParts': sum(bool(re.fullmatch(r'ppt/(?:slides/)?charts/[^/]+\.xml', name)) for name in source.namelist()),
                'chartRelationshipParts': sum('/charts/_rels/' in name for name in source.namelist()),
                'embeddedWorkbookParts': sum(name.startswith('ppt/embeddings/') for name in source.namelist()),
            }
        return {
            'visibleChangedSlides': visible, 'noteChangedSlides': sorted(notes),
            'changedTextNodes': len(edits), 'changedParts': changed_parts,
            'unchangedParts': len(source.namelist()) - len(changed_parts),
            'totalParts': len(source.namelist()), 'allOtherSlideBytesIdentical': True,
            'allOtherPackagePartsByteIdentical': True, 'all44CitationTailsVerbatim': True,
            'demoSlideAndNotesByteIdentical': True,
            'unchangedDrawingsGeometryAndStyles': True,
            'protectedParts': protected_counts,
        }


if __name__ == '__main__':
    if len(sys.argv) != 6:
        raise SystemExit('Usage: source.pptx authored.pptx output.pptx manifest.json source-sha256')
    manifest = json.loads(Path(sys.argv[4]).read_text())
    print(json.dumps(preserve(*map(Path, sys.argv[1:4]), manifest, sys.argv[5])))
