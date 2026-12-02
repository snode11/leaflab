"""Verify and deliver the aligned pack without overwriting earlier editions."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

from preserve_leaflab_story_parts_20261102 import TEXT_NODE, text_value, note_text, citation_tail, normalize

ROOT = Path(__file__).resolve().parents[1]
DOWNLOADS = Path('/Users/virayatta/Downloads')
PRIVATE = Path('/Users/virayatta/Library/Application Support/LeafLab-Aligned-Team-Pack-20261102')
PPT_PROOF = Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.aligned-story-20261102')
PREFIX = 'LeafLab_Aligned_Team_Pack_2026-11-02/'
ARCHIVE = DOWNLOADS / 'LeafLab_Aligned_Presentation_and_Team_Pack_2026-11-02.zip'
PPT_NAME = 'LeafLab_Aligned_Story_44_Slides_2026-11-02.pptx'
PDF_NAMES = ['LeafLab_Whole_Project_Team_Guide_2026-11-02.pdf',
             'LeafLab_Aligned_QA_Preparation_2026-11-02.pdf'] + [
    f'LeafLab_Member_{n}_Aligned_Story_Script_2026-11-02.pdf' for n in (1, 2, 3)]
EVIDENCE_PATHS = [
    'docs/research/FLOWERS102_FINAL_TEST_FINDINGS.md',
    'docs/research/FLOWERS102_FINAL_TEST_CLASSES.md',
    'docs/research/FLOWERS102_FINAL_TEST_METHODS.md',
    'docs/research/FLOWERS102_VIEW_TRANSFER_METHODS.md',
    'docs/research/FLOWERS102_RESEARCH_REVIEW.md',
    'docs/research/FLOWERS102_DINOV2_FINDINGS.md',
    'docs/research/FLOWERS102_DISTILLATION_FINDINGS.md',
    'docs/expert_demo_handoff/2026-10-30-ambitious/02_RESEARCH_AND_EVIDENCE.md',
    'docs/research/PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md',
    'docs/research/ADAPTIVE_MEASUREMENT_DIAGNOSIS_20261026.md',
    'docs/research/FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md',
    'docs/research/FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md',
    'catalog/research-studies.json',
    'docs/WHOLE_DEMO_PRESENTATION_AUDIT_20261102.md',
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def strict_json(data):
    def reject(value):
        raise ValueError(f'Non-finite JSON: {value}')
    return json.loads(data, parse_constant=reject)


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode()


def verify_deck():
    proof = strict_json((PPT_PROOF / 'proof.json').read_bytes())
    manifest = strict_json((PPT_PROOF / 'edit-manifest.json').read_bytes())
    deck = DOWNLOADS / PPT_NAME
    assert sha(deck.read_bytes()) == proof['finalSha256']
    assert sha(Path(proof['source']).read_bytes()) == proof['sourceSha256']
    narration = Path(proof['narration']).read_bytes()
    assert sha(narration) == proof['narrationSha256']
    sections = re.findall(r'^### (\d{2}) —[^\n]+\n(.*?)(?=^### \d{2} —|^## |\Z)', narration.decode(), re.M | re.S)
    assert [int(n) for n, _ in sections] == list(range(1, 45))
    spoken = [re.search(r'^\*\*Say:\*\* (.+)$', body, re.M).group(1) for _, body in sections]
    with ZipFile(proof['source']) as old, ZipFile(deck) as new:
        assert new.testzip() is None
        assert old.namelist() == new.namelist()
        slides = [n for n in new.namelist() if re.fullmatch(r'ppt/slides/slide\d+\.xml', n)]
        notes = [n for n in new.namelist() if re.fullmatch(r'ppt/notesSlides/notesSlide\d+\.xml', n)]
        assert len(slides) == len(notes) == 44
        changed = [n for n in new.namelist() if old.read(n) != new.read(n)]
        assert set(changed) == set(proof['closure']['changedParts'])
        tables = 0
        for number in range(1, 45):
            name = f'ppt/slides/slide{number}.xml'
            original, current = old.read(name), new.read(name)
            xml = ET.fromstring(current)
            assert xml.attrib.get('show', '1') != '0'
            tables += sum(1 for _ in xml.iter('{http://schemas.openxmlformats.org/drawingml/2006/main}tbl'))
            # Reverse only the declared text nodes. Everything else must be exact.
            substitutions = []
            for edit in (e for e in manifest['edits'] if e['slide'] == number):
                before = [m for m in TEXT_NODE.finditer(original) if text_value(m.group()) == edit['old']]
                after = [m for m in TEXT_NODE.finditer(current) if text_value(m.group()) == edit['new']]
                assert len(before) == len(after) == 1
                substitutions.append((after[0].start(), after[0].end(), before[0].group()))
            restored = current
            for start, end, node in sorted(substitutions, reverse=True):
                restored = restored[:start] + node + restored[end:]
            assert restored == original, number
            name = f'ppt/notesSlides/notesSlide{number}.xml'
            note = note_text(new.read(name))
            assert citation_tail(note) == citation_tail(note_text(old.read(name)))
            assert normalize(spoken[number - 1]) in normalize(note)
        assert tables == 12
        assert old.read('ppt/slides/slide41.xml') == new.read('ppt/slides/slide41.xml')
        assert old.read('ppt/notesSlides/notesSlide41.xml') == new.read('ppt/notesSlides/notesSlide41.xml')
        assert sum(n.startswith('ppt/media/') for n in new.namelist()) == 64
    for item in proof['delivered']:
        assert sha(Path(item['path']).read_bytes()) == item['sha256']
    return proof


def main():
    # Complete all source checks before any delivery writes.
    for target in [ARCHIVE, PRIVATE / 'package-verification.json'] + [DOWNLOADS / n for n in PDF_NAMES]:
        if target.exists():
            raise FileExistsError(f'Inspect existing delivery instead of overwriting: {target}')
    owner = verify_deck()
    payload = {}

    def add(name, data):
        assert name not in payload and not name.startswith('/') and '..' not in Path(name).parts
        payload[name] = data

    def add_file(name, path):
        add(name, Path(path).read_bytes())

    add_file('00_START_HERE.md', ROOT / 'docs/presentation/LEAFLAB_ALIGNED_PACK_START_HERE_20261102.md')
    add_file('Presentation/' + PPT_NAME, DOWNLOADS / PPT_NAME)
    pdf_proofs = []
    for index, name in enumerate(PDF_NAMES):
        proof = strict_json((PRIVATE / (Path(name).stem + '.json')).read_bytes())
        data = (ROOT / 'output/pdf' / name).read_bytes()
        assert sha(data) == proof['sha256']
        assert sha(Path(proof['source']).read_bytes()) == proof['source_sha256']
        assert not proof['missing_blocks'] and proof['out_of_page_characters'] == 0
        folder = ['Team Guide', 'Q&A'][index] if index < 2 else 'Member Scripts'
        add(folder + '/' + name, data)
        source_name = ['LEAFLAB_TEAM_STORY_GUIDE_20261102.md', 'LEAFLAB_ALIGNED_QA_PREPARATION_20261102.md'][index] if index < 2 else Path(proof['source']).name
        add_file(folder + '/' + source_name, proof['source'])
        pdf_proofs.append({k: proof[k] for k in ['sha256', 'bytes', 'pages', 'checked_source_blocks', 'missing_blocks', 'out_of_page_characters']})
        pdf_proofs[-1].update(file=folder + '/' + name, visual_review='All final pages visually inspected; no material clipping, overlap or missing content observed.')
    assert [p['pages'] for p in pdf_proofs] == [18, 27, 5, 6, 6]
    assert sum(p['checked_source_blocks'] for p in pdf_proofs) == 1225
    for stem in ['LEAFLAB_STORY_CONTRACT', 'LEAFLAB_ALIGNED_STORY_NARRATION', 'LEAFLAB_TEAM_COVERAGE_MAP', 'LEAFLAB_RESEARCH_HISTORY_INDEX', 'LEAFLAB_REHEARSAL_AND_MEMORY_CUES']:
        name = stem + '_20261102.md'
        add_file('Shared/' + name, ROOT / 'docs/presentation' / name)
    qa = payload['Q&A/LEAFLAB_ALIGNED_QA_PREPARATION_20261102.md'].decode()
    assert re.findall(r'^### Q(\d+)\.', qa, re.M) == [f'{n:02}' for n in range(1, 41)]
    history = payload['Shared/LEAFLAB_RESEARCH_HISTORY_INDEX_20261102.md'].decode()
    assert len(re.findall(r'^## \d{2}\. ', history, re.M)) == 38
    cues = payload['Shared/LEAFLAB_REHEARSAL_AND_MEMORY_CUES_20261102.md'].decode()
    assert len(re.findall(r'^\| \d{2} \|', cues, re.M)) == 44
    index = ['# Evidence in this pack', '', 'These are existing reports, copied byte-for-byte. Different populations and protocols stay separate. They are not new analyses. The aligned 44-slide deck and Shared files govern the current speaking order.', '', 'The historical demo audit may mention the earlier 50-slide edition. It is included for model/action provenance only, not as the current slide count or a fresh demo run.', '', '| Included file | Repository source |', '| --- | --- |']
    for source in EVIDENCE_PATHS:
        name = Path(source).name
        add_file('Evidence/' + name, ROOT / source)
        index.append(f'| `{name}` | `{source}` |')
    add('Evidence/INDEX.md', ('\n'.join(index) + '\n').encode())
    fonts_archive = DOWNLOADS / 'LeafLab_Demo_Presentation_Update_2026-11-02.zip'
    with ZipFile(fonts_archive) as archive:
        fonts = [n for n in archive.namelist() if n.startswith('LeafLab_Update_2026-11-02/fonts/') and not n.endswith('/')]
        assert len(fonts) == 8
        for name in fonts:
            add('Fonts/' + Path(name).name, archive.read(name))
    diagrams = Path('/Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031/illustrated/assets')
    for name in ['03_compact_model.svg', '04_teaching_recipes.svg', '05_fair_comparison.svg']:
        add_file('Diagrams/' + name, diagrams / name)
    verification = {
        'edition': '2026-11-02 aligned team pack', 'verified_at_utc': datetime.now(timezone.utc).isoformat(),
        'presentation': {'file': 'Presentation/' + PPT_NAME, 'sha256': owner['finalSha256'],
            'main_slides': 44, 'hidden_qa_slides': 0, 'synchronized_notes': 44,
            'native_tables': 12, 'native_charts_with_workbook': 1, 'separate_media_parts': 64,
            'changed_text_nodes': 14, 'changed_visible_slides': owner['visibleChangedSlides'],
            'unchanged_package_parts': 252, 'unchanged_geometry_and_styles': True,
            'demo_slide_and_notes_byte_identical': True, 'citation_tails_verbatim': True,
            'rendered_review': 'Presentation owner rendered and visually reviewed all 44 slides.',
            'native_powerpoint_review': 'Main inspected all ten changed slides and slide 11 in desktop PowerPoint, with no material visual defect observed. Not a new native inspection of all 44 slides.'},
        'pdfs': pdf_proofs, 'total_pdf_pages': 62,
        'pdf_script_layout': 'Rehearse together advice moves before Your slides in PDFs; all source wording is retained.',
        'coverage': {'questions': 40, 'catalog_records': 38, 'memory_cues': 44, 'illustrative_diagrams': 5},
        'focused_tests': {'narration': 7, 'package_custody': 8, 'pdf_helpers': 3, 'all_passed': True},
        'review': 'Existing C owner reviewed evidence and wording; two important findings were corrected (feature-transfer epochs and submitted-versus-running action state). Internal AI review, not independent scientific or human approval.',
        'pacing': owner['pacing'],
        'unchanged': ['application', 'demo service and browser state', 'model weights', 'datasets', 'research results'],
        'not_performed': ['new training', 'new inference', 'GPU operation', 'Git publication'],
        'human_checks_remaining': ['Timed three-person rehearsal including actual demo', 'Physical projector/laptop readability', 'Real names and truthful contribution attribution', 'Institutional disclosure requirements'],
    }
    add('VERIFICATION.json', json_bytes(verification))
    manifest = {'scope': 'Every payload member except this manifest; archive hash is recorded externally.',
                'files': [{'path': name, 'bytes': len(data), 'sha256': sha(data)} for name, data in sorted(payload.items())]}
    add('MANIFEST.json', json_bytes(manifest))
    for name, data in payload.items():
        if name.endswith('.json'):
            strict_json(data)
    for name in PDF_NAMES:
        data = (ROOT / 'output/pdf' / name).read_bytes()
        with (DOWNLOADS / name).open('xb') as handle:
            handle.write(data)
        assert (DOWNLOADS / name).read_bytes() == data
    with ZipFile(ARCHIVE, 'x', compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for name, data in sorted(payload.items()):
            archive.writestr(PREFIX + name, data)
    with ZipFile(ARCHIVE) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(payload)
        for name, data in payload.items():
            assert archive.read(PREFIX + name) == data
        saved_manifest = strict_json(archive.read(PREFIX + 'MANIFEST.json'))
        for item in saved_manifest['files']:
            data = archive.read(PREFIX + item['path'])
            assert len(data) == item['bytes'] and sha(data) == item['sha256']
    final = {'archive': str(ARCHIVE), 'bytes': ARCHIVE.stat().st_size, 'sha256': sha(ARCHIVE.read_bytes()),
             'members': len(payload), 'manifest_verified_payloads': len(manifest['files']),
             'uncompressed_bytes': sum(map(len, payload.values())), 'all_bytes_read_back': True,
             'zip_crc_passed': True, 'strict_json_passed': True, 'presentation_sha256': owner['finalSha256'],
             'pdfs': [str(DOWNLOADS / n) for n in PDF_NAMES], 'verification': verification}
    with (PRIVATE / 'package-verification.json').open('xb') as handle:
        handle.write(json_bytes(final))
    print(json.dumps({k: v for k, v in final.items() if k != 'verification'}, indent=2))


if __name__ == '__main__':
    main()
