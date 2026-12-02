"""Apply the public API's 50-to-44 deletion without rewriting retained content.

Only package membership, slide-list relationships, content-type declarations and
document counts change. No slide, note, master, layout or media is reauthored.
"""
from copy import copy
import hashlib
import json
from pathlib import Path
import posixpath
import re
import sys
from urllib.parse import unquote
import xml.etree.ElementTree as ET
from zipfile import ZipFile

P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PRESENTATION = 'ppt/presentation.xml'
PRESENTATION_RELS = 'ppt/_rels/presentation.xml.rels'


def ordered_slides(parts):
    relationships = {item.get('Id'): item.get('Target') for item in ET.fromstring(parts[PRESENTATION_RELS])}
    entries = ET.fromstring(parts[PRESENTATION]).find(f'{{{P}}}sldIdLst')
    return [(item.get(f'{{{R}}}id'), posixpath.normpath(posixpath.join('ppt', relationships[item.get(f'{{{R}}}id')])).lstrip('/')) for item in entries]


def remove_nodes(payload, tag, attribute, values):
    text = payload.decode('utf-8')
    removed = []

    def keep_or_remove(match):
        value = re.search(r'\b' + re.escape(attribute) + r'="([^"]*)"', match[0])
        if value and value[1] in values:
            removed.append(value[1])
            return ''
        return match[0]

    text = re.sub(r'<(?:\w+:)?' + tag + r'\b[^>]*/>', keep_or_remove, text)
    if set(removed) != values or len(removed) != len(values):
        raise ValueError(f'Unexpected {tag} references during bounded removal')
    return text.encode('utf-8')


def closed_relationships(parts):
    for name, payload in parts.items():
        if not name.endswith('.rels'):
            continue
        if name == '_rels/.rels':
            owner = ''
        else:
            folder, filename = name.rsplit('/_rels/', 1)
            owner = folder + '/' + filename[:-5]
            if owner not in parts:
                raise ValueError(f'Orphan relationship part: {name}')
        for relation in ET.fromstring(payload):
            if relation.get('TargetMode') == 'External':
                continue
            target = unquote(relation.get('Target').split('#', 1)[0])
            resolved = target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join(posixpath.dirname(owner), target))
            if resolved not in parts:
                raise ValueError(f'Dangling relationship: {name} -> {resolved}')
    for override in ET.fromstring(parts['[Content_Types].xml']):
        if override.tag.endswith('Override') and override.get('PartName').lstrip('/') not in parts:
            raise ValueError('Orphan content-type declaration')


def retain(source_path, authored_path, output_path, expected_sha):
    if output_path.exists() or output_path.resolve() in {source_path.resolve(), authored_path.resolve()}:
        raise ValueError('Use a new private destination')
    if hashlib.sha256(source_path.read_bytes()).hexdigest() != expected_sha:
        raise ValueError('Source SHA does not match accepted identity')
    with ZipFile(source_path) as source, ZipFile(authored_path) as authored:
        parts = {name: source.read(name) for name in source.namelist()}
        authored_parts = {name: authored.read(name) for name in [PRESENTATION, PRESENTATION_RELS]}
        source_order = ordered_slides(parts)
        if len(source_order) != 50 or len(ordered_slides(authored_parts)) != 44:
            raise ValueError('Expected accepted 50-slide source and public 44-slide export')
        if [name for _, name in source_order] != [f'ppt/slides/slide{n}.xml' for n in range(1, 51)]:
            raise ValueError('Unexpected original slide order')
        if re.search(rb'<(?:\w+:)?(?:custShowLst|sectionLst)\b', parts[PRESENTATION]):
            raise ValueError('Unexpected custom-show or section references require separate review')

        removed = set()
        for n in range(45, 51):
            slide = f'ppt/slides/slide{n}.xml'
            if ET.fromstring(parts[slide]).get('show') not in {'0', 'false'}:
                raise ValueError('Expected hidden Q&A slides 45–50')
            removed.update({slide, f'ppt/slides/_rels/slide{n}.xml.rels',
                            f'ppt/notesSlides/notesSlide{n}.xml', f'ppt/notesSlides/_rels/notesSlide{n}.xml.rels'})
        if not removed.issubset(parts):
            raise ValueError('Missing Q&A slide/note relationship parts')
        final_parts = {name: value for name, value in parts.items() if name not in removed}
        removed_ids = {rid for rid, _ in source_order[44:]}
        final_parts[PRESENTATION] = remove_nodes(parts[PRESENTATION], 'sldId', 'r:id', removed_ids)
        final_parts[PRESENTATION_RELS] = remove_nodes(parts[PRESENTATION_RELS], 'Relationship', 'Id', removed_ids)
        removed_xml = {'/' + name for name in removed if name.endswith('.xml')}
        final_parts['[Content_Types].xml'] = remove_nodes(parts['[Content_Types].xml'], 'Override', 'PartName', removed_xml)
        app = parts['docProps/app.xml'].decode('utf-8')
        for tag, count in [('Slides', 44), ('Notes', 44), ('HiddenSlides', 0)]:
            app, replacements = re.subn(r'(<(?:\w+:)?' + tag + r'>)\d+(</(?:\w+:)?' + tag + r'>)', lambda match: match[1] + str(count) + match[2], app)
            if replacements != 1:
                raise ValueError('Unexpected document count: ' + tag)
        final_parts['docProps/app.xml'] = app.encode('utf-8')
        if ordered_slides(final_parts) != source_order[:44]:
            raise ValueError('Retained slide order changed')
        closed_relationships(final_parts)
        for n in range(1, 45):
            for name in [f'ppt/slides/slide{n}.xml', f'ppt/slides/_rels/slide{n}.xml.rels',
                         f'ppt/notesSlides/notesSlide{n}.xml', f'ppt/notesSlides/_rels/notesSlide{n}.xml.rels']:
                assert final_parts[name] == parts[name], name
        changed = [name for name, value in final_parts.items() if value != parts[name]]
        expected_changes = {PRESENTATION, PRESENTATION_RELS, '[Content_Types].xml', 'docProps/app.xml'}
        if set(changed) != expected_changes:
            raise ValueError('Unexpected changed package parts')
        with ZipFile(output_path, 'x') as output:
            for entry in source.infolist():
                if entry.filename in final_parts:
                    output.writestr(copy(entry), final_parts[entry.filename])
        with ZipFile(output_path) as output:
            assert {name: output.read(name) for name in output.namelist()} == final_parts
    return {'retainedSlides': 44, 'removedSlides': [45, 46, 47, 48, 49, 50],
            'removedParts': sorted(removed), 'changedParts': changed,
            'unchangedParts': len(final_parts) - len(changed), 'outputParts': len(final_parts),
            'allRetainedSlidesAndNotesByteIdentical': True, 'allOtherRetainedPartsByteIdentical': True,
            'orderedSlideIdsPreserved': True, 'noDanglingRelationships': True,
            'noOrphanQANotesOrRels': True, 'customShowsAndSections': 'absent in source and output'}


if __name__ == '__main__':
    if len(sys.argv) != 5:
        raise SystemExit('Usage: source.pptx public-44-export.pptx new-output.pptx expected-source-sha256')
    print(json.dumps(retain(*map(Path, sys.argv[1:4]), sys.argv[4])))
