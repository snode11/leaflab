"""Bounded custody adapter for a public-API-authored Flowers deck.

Artifact Tool owns text/table/image/notes edits and slide selection. This adapter
copies those authored words and image objects into the original package, keeping
unaffected template drawing styles, diagrams, chart and workbook bytes intact.
"""
from copy import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import posixpath
import re
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
TEXT_NODE = re.compile(rb'<a:t(?:\s[^>]*)?>.*?</a:t>', re.S)
SHAPE = re.compile(rb'<p:sp\b.*?</p:sp>', re.S)
PICTURE = re.compile(rb'<p:pic\b.*?</p:pic>', re.S)
TABLE_CELL = re.compile(rb'<a:tc\b.*?</a:tc>', re.S)
MAPPING = [1,5,6,8,10,11,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,41,42,44]

_spec = importlib.util.spec_from_file_location('leaflab_main_custody', Path(__file__).with_name('retain_leaflab_main_parts_20261102.py'))
_custody = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_custody)


def validate_mapping(mapping):
    if mapping != MAPPING:
        raise ValueError('Expected the approved 32-slide Flowers source mapping')


def wrapped(fragment):
    fragment = re.sub(rb'^\s*<\?xml[^?]*\?>', b'', fragment)
    return ET.fromstring(b'<root xmlns:a="' + A.encode() + b'" xmlns:p="' + P.encode() + b'" xmlns:r="' + R.encode() + b'">' + fragment + b'</root>')


def text_value(fragment):
    return '\n'.join(''.join(node.text or '' for node in paragraph.iter('{' + A + '}t'))
                     for paragraph in wrapped(fragment).iter('{' + A + '}p')).strip()


def copy_text_nodes(original, authored):
    before, after = list(TEXT_NODE.finditer(original)), list(TEXT_NODE.finditer(authored))
    if not before or len(before) != len(after):
        raise ValueError('Unexpected text-run restructuring requires separate review')
    result = original
    for source, target in reversed(list(zip(before, after))):
        result = result[:source.start()] + target.group() + result[source.end():]
    return result


def substitute_shape(payload, authored, old, new, name=None):
    def matches(fragment, text):
        if text_value(fragment) != text:
            return False
        if name is None:
            return True
        return wrapped(fragment).find('.//{' + P + '}cNvPr').get('name') == name
    before = [m for m in SHAPE.finditer(payload) if matches(m.group(), old)]
    after = [m for m in SHAPE.finditer(authored) if matches(m.group(), new)]
    if len(before) != 1 or len(after) != 1:
        raise ValueError(f'Expected exact editable shape: {old!r} -> {new!r}')
    found = before[0]
    replacement = copy_text_nodes(found.group(), after[0].group())
    return payload[:found.start()] + replacement + payload[found.end():]


def picture_binding(parts, slide_number, image_index):
    slide_name = f'ppt/slides/slide{slide_number}.xml'
    match = list(PICTURE.finditer(parts[slide_name]))[image_index]
    rid = wrapped(match.group()).find('.//{' + A + '}blip').get('{' + R + '}embed')
    rels_name = f'ppt/slides/_rels/slide{slide_number}.xml.rels'
    relation = next(rel for rel in ET.fromstring(parts[rels_name]) if rel.get('Id') == rid)
    media = posixpath.normpath(posixpath.join('ppt/slides', relation.get('Target'))).lstrip('/')
    return match, rid, rels_name, media


def assets(source_path, destination, image_edits, expected_sha):
    source_path, destination = Path(source_path), Path(destination)
    if hashlib.sha256(source_path.read_bytes()).hexdigest() != expected_sha:
        raise ValueError('Source identity changed')
    destination.mkdir(exist_ok=True)
    results = []
    with ZipFile(source_path) as source:
        parts = {name: source.read(name) for name in source.namelist()}
        for edit in image_edits:
            _, _, _, media = picture_binding(parts, edit['sourceSlide'], edit['sourceImage'])
            payload = parts[media]
            target = destination / f"s{edit['sourceSlide']}-i{edit['sourceImage']}{Path(media).suffix}"
            if target.exists():
                if target.read_bytes() != payload:
                    raise ValueError('Refuse to overwrite a different private source asset')
            else:
                target.write_bytes(payload)
            results.append({**edit, 'path': str(target), 'sourcePart': media,
                            'sha256': hashlib.sha256(payload).hexdigest()})
    return results


def preserve(source_path, authored_path, selected_path, output_path, manifest, expected_sha):
    source_path, authored_path, selected_path, output_path = map(Path, (source_path, authored_path, selected_path, output_path))
    validate_mapping(manifest['mapping'])
    if output_path.exists() or output_path.resolve() in {p.resolve() for p in [source_path, authored_path, selected_path]}:
        raise ValueError('Use a fresh private package destination')
    if hashlib.sha256(source_path.read_bytes()).hexdigest() != expected_sha:
        raise ValueError('Source identity changed')
    with ZipFile(source_path) as source, ZipFile(authored_path) as authored, ZipFile(selected_path) as selected:
        parts = {name: source.read(name) for name in source.namelist()}
        authored_parts = {name: authored.read(name) for name in authored.namelist()}
        selected_parts = {name: selected.read(name) for name in selected.namelist()}
        order = _custody.ordered_slides(parts)
        authored_order = _custody.ordered_slides(authored_parts)
        selected_order = _custody.ordered_slides(selected_parts)
        if len(order) != 44 or len(authored_order) != 44 or len(selected_order) != 32:
            raise ValueError('Expected source and authored 44 slides, then selected public 32-slide export')
        if [name for _,name in order] != [f'ppt/slides/slide{n}.xml' for n in range(1,45)]:
            raise ValueError('Source slide parts must follow the inspected original order')
        for (_, part), title in zip(selected_order, manifest['titles']):
            if title not in text_value(selected_parts[part]):
                raise ValueError('Public slide selection does not match approved title order')
            if ET.fromstring(selected_parts[part]).get('show') in {'0','false'}:
                raise ValueError('No hidden pages in the public selection')

        final_parts = dict(parts)
        for edit in manifest['edits']:
            name = f"ppt/slides/slide{edit['slide']}.xml"
            final_parts[name] = substitute_shape(final_parts[name], authored_parts[name], edit['old'], edit['new'])
        for new_number, old_number in enumerate(MAPPING,1):
            if old_number == new_number:
                continue
            name = f'ppt/slides/slide{old_number}.xml'
            final_parts[name] = substitute_shape(final_parts[name], authored_parts[name], f'{old_number:02}', f'{new_number:02}', name='folio')
        for edit in manifest['tableEdits']:
            name = f"ppt/slides/slide{edit['slide']}.xml"
            source_table = wrapped(final_parts[name]).find('.//{' + A + '}tbl')
            columns = len(source_table.find('{' + A + '}tblGrid'))
            index = edit['row'] * columns + edit['column']
            before = list(TABLE_CELL.finditer(final_parts[name]))[index]
            after = list(TABLE_CELL.finditer(authored_parts[name]))[index]
            if text_value(before.group()) != edit['old'] or text_value(after.group()) != edit['new']:
                raise ValueError('Native table cell differs from the reviewed manifest')
            replacement = copy_text_nodes(before.group(), after.group())
            final_parts[name] = final_parts[name][:before.start()] + replacement + final_parts[name][before.end():]
        image_proofs = []
        for edit in manifest['imageEdits']:
            number, index = edit['slide'], edit['image']
            name = f'ppt/slides/slide{number}.xml'
            before, rid, rels_name, _ = picture_binding(final_parts,number,index)
            after, authored_rid, _, authored_media = picture_binding(authored_parts,number,index)
            _, _, _, desired_media = picture_binding(parts,edit['sourceSlide'],edit['sourceImage'])
            if authored_parts[authored_media] != parts[desired_media]:
                raise ValueError('Publicly authored image bytes differ from the authentic source asset')
            replacement = after.group().replace(('r:embed="'+authored_rid+'"').encode(),('r:embed="'+rid+'"').encode())
            source_id = wrapped(before.group()).find('.//{' + P + '}cNvPr').get('id')
            replacement = re.sub(rb'(<p:cNvPr\b[^>]*\bid=")[^"]+("[^>]*>)',lambda m:m[1]+source_id.encode()+m[2],replacement,count=1)
            final_parts[name] = final_parts[name][:before.start()] + replacement + final_parts[name][before.end():]
            def replace_target(match):
                if re.search(rb'\bId="' + re.escape(rid.encode()) + rb'"',match[0]):
                    target=posixpath.relpath(desired_media,'ppt/slides').encode()
                    return re.sub(rb'\bTarget="[^"]+"',b'Target="'+target+b'"',match[0],count=1)
                return match[0]
            final_parts[rels_name] = re.sub(rb'<(?:\w+:)?Relationship\b[^>]*/>',replace_target,final_parts[rels_name])
            image_proofs.append({'slide':number,'image':index,'sourceMedia':desired_media,'sha256':hashlib.sha256(parts[desired_media]).hexdigest()})
        for number_string, expected in manifest['notes'].items():
            number=int(number_string)
            name=f'ppt/notesSlides/notesSlide{number}.xml'
            payload=authored_parts[name]
            if re.search(rb'\br:(?:id|embed|link)\s*=',payload):
                raise ValueError('Notes introduce unexpected relationship references')
            if ' '.join(text_value(payload).split()) != ' '.join(expected.split()):
                raise ValueError(f'Notes do not match the narration source on original slide {number}')
            final_parts[name]=payload

        removed_numbers=sorted(set(range(1,45))-set(MAPPING))
        removed=set()
        for n in removed_numbers:
            removed.update([f'ppt/slides/slide{n}.xml',f'ppt/slides/_rels/slide{n}.xml.rels',f'ppt/notesSlides/notesSlide{n}.xml',f'ppt/notesSlides/_rels/notesSlide{n}.xml.rels'])
        final_parts={name:payload for name,payload in final_parts.items() if name not in removed}
        removed_ids={rid for number,(rid,_) in enumerate(order,1) if number not in MAPPING}
        final_parts[_custody.PRESENTATION]=_custody.remove_nodes(parts[_custody.PRESENTATION],'sldId','r:id',removed_ids)
        final_parts[_custody.PRESENTATION_RELS]=_custody.remove_nodes(parts[_custody.PRESENTATION_RELS],'Relationship','Id',removed_ids)
        final_parts['[Content_Types].xml']=_custody.remove_nodes(parts['[Content_Types].xml'],'Override','PartName',{'/'+name for name in removed if name.endswith('.xml')})
        app=parts['docProps/app.xml'].decode()
        for tag,value in [('Slides',32),('Notes',32),('HiddenSlides',0)]:
            app,count=re.subn(r'(<(?:\w+:)?'+tag+r'>)\d+(</(?:\w+:)?'+tag+r'>)',lambda m:m[1]+str(value)+m[2],app)
            if count!=1:raise ValueError('Unexpected document count '+tag)
        final_parts['docProps/app.xml']=app.encode()
        if _custody.ordered_slides(final_parts) != [order[n-1] for n in MAPPING]:
            raise ValueError('Retained original slide IDs changed order')
        _custody.closed_relationships(final_parts)
        if any(ET.fromstring(final_parts[part]).get('show') in {'0','false'} for _,part in _custody.ordered_slides(final_parts)):
            raise ValueError('Hidden slide remains')
        protected=[name for name in final_parts if name.startswith(('ppt/slideMasters/','ppt/slideLayouts/','ppt/theme/','ppt/media/','ppt/embeddings/')) or '/charts/' in name]
        if any(final_parts[name]!=parts[name] for name in protected):
            raise ValueError('Unrelated template, media, chart, or workbook bytes changed')
        for n in MAPPING:
            root=ET.fromstring(final_parts[f'ppt/slides/slide{n}.xml'])
            visible=' '.join(t.text or '' for t in root.iter('{'+A+'}t'))
            if re.search(r'Tomato|Qwen|blight|disease',visible,re.I):
                raise ValueError('Off-scope visible text remains on source slide '+str(n))
        with ZipFile(output_path,'x') as output:
            for entry in source.infolist():
                if entry.filename in final_parts:
                    output.writestr(copy(entry),final_parts[entry.filename])
        changed=[name for name in final_parts if final_parts[name]!=parts[name]]
        return {'retainedSlides':32,'orderedSourceSlides':MAPPING,'removedSlides':removed_numbers,'removedParts':sorted(removed),'changedParts':changed,'unchangedParts':len(final_parts)-len(changed),'protectedPartsByteIdentical':len(protected),'allMastersLayoutsThemesMediaChartsWorkbooksByteIdentical':True,'originalSlideIdsRetained':True,'noHiddenSlides':True,'noDanglingRelationships':True,'nativeTableCellEdits':len(manifest['tableEdits']),'imageEdits':image_proofs,'synchronizedNotes':len(manifest['notes'])}


if __name__=='__main__':
    if sys.argv[1]=='--assets':
        print(json.dumps(assets(sys.argv[2],sys.argv[3],json.loads(Path(sys.argv[4]).read_text())['imageEdits'],sys.argv[5])))
    elif sys.argv[1]=='--preserve':
        print(json.dumps(preserve(*sys.argv[2:6],json.loads(Path(sys.argv[6]).read_text()),sys.argv[7])))
    else:
        raise SystemExit('Use --assets or --preserve')
