"""Deliver the checked Flowers edition once, without expanded duplicate assets."""
from datetime import datetime, timezone
import hashlib
import html
import io
import json
from pathlib import Path, PurePosixPath
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
DOWNLOADS = Path('/Users/virayatta/Downloads')
PRIVATE = Path('/Users/virayatta/Library/Application Support/LeafLab-Flowers-Focus-Team-Pack-20261102')
DECK_PROOF = Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.flowers-focus-checked-20261102')
PREFIX = 'LeafLab_Flowers_Focus_2026-11-02/'
ARCHIVE = DOWNLOADS / 'LeafLab_Flowers_Focus_Presentation_and_Team_Pack_2026-11-02.zip'
PPT = 'LeafLab_Flowers_Focus_32_Slides_2026-11-02.pptx'
PREVIEW = 'LeafLab_Flowers_Focus_32_Slides_2026-11-02_Preview.pdf'
PDFS = [
    ('Team Guide', 'LeafLab_Flowers_Focus_Team_Guide_2026-11-02.pdf', 10),
    ('Q&A', 'LeafLab_Flowers_Focus_QA_Preparation_2026-11-02.pdf', 8),
    ('Demo Guide', 'LeafLab_Flowers_Focus_Demo_Guide_2026-11-02.pdf', 5),
] + [('Member Scripts', f'LeafLab_Member_{n}_Flowers_Focus_Script_2026-11-02.pdf', pages)
     for n, pages in [(1, 5), (2, 5), (3, 4)]]
EVIDENCE = [
    'FLOWERS102_FINAL_TEST_FINDINGS.md', 'FLOWERS102_FINAL_TEST_CLASSES.md',
    'FLOWERS102_FINAL_TEST_METHODS.md', 'FLOWERS102_VIEW_TRANSFER_METHODS.md',
    'PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md',
    'FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md',
    'FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md',
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def strict_json(data):
    def reject(value):
        raise ValueError(f'Non-finite JSON: {value}')
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f'Duplicate JSON key: {key}')
            result[key] = value
        return result
    return json.loads(data, parse_constant=reject, object_pairs_hook=unique)


def json_bytes(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode()


def verify_deck():
    proof = strict_json((DECK_PROOF / 'proof.json').read_bytes())
    review = strict_json((DECK_PROOF / 'review-proof.json').read_bytes())
    assert sha((DOWNLOADS / PPT).read_bytes()) == proof['finalSha256'] == review['finalSha256']
    assert sha(Path(proof['source']).read_bytes()) == proof['sourceSha256']
    assert sha(Path(proof['narration']).read_bytes()) == proof['narrationSha256']
    for item in proof['delivered']:
        data = Path(item['path']).read_bytes()
        assert len(data) == item['bytes'] and sha(data) == item['sha256']
    assert review['slideCount'] == 32 and review['hiddenSlideCount'] == 0
    assert review['visualReview']['slides'] == list(range(1, 33))
    with ZipFile(DOWNLOADS / PPT) as archive:
        assert archive.testzip() is None
        slides = [n for n in archive.namelist() if re.fullmatch(r'ppt/slides/slide\d+\.xml', n)]
        notes = [n for n in archive.namelist() if re.fullmatch(r'ppt/notesSlides/notesSlide\d+\.xml', n)]
        assert len(slides) == len(notes) == 32
        tables = 0
        for name in slides:
            root = ET.fromstring(archive.read(name))
            assert root.attrib.get('show', '1') != '0'
            tables += sum(1 for _ in root.iter('{http://schemas.openxmlformats.org/drawingml/2006/main}tbl'))
        assert tables == 8
        content_types = ET.fromstring(archive.read('[Content_Types].xml'))
        charts = [node.attrib['PartName'].lstrip('/') for node in content_types
                  if node.attrib.get('ContentType') ==
                  'application/vnd.openxmlformats-officedocument.drawingml.chart+xml']
        assert len(charts) == 1
        assert ET.fromstring(archive.read(charts[0])).tag == \
            '{http://schemas.openxmlformats.org/drawingml/2006/chart}chartSpace'
        assert 'ppt/embeddings/chart-data-snapshot-001.xlsx' in archive.namelist()
    assert len(PdfReader(DOWNLOADS / PREVIEW).pages) == 32
    return proof, review


def main():
    # Refuse uncertain or repeated delivery. Inspection comes before recovery.
    targets = [ARCHIVE, PRIVATE / 'package-verification.json'] + [DOWNLOADS / n for _, n, _ in PDFS]
    for target in targets:
        if target.exists():
            raise FileExistsError(f'Inspect existing delivery; do not overwrite: {target}')
    owner, review = verify_deck()
    payload = {}

    def add(name, data):
        path = PurePosixPath(name)
        assert name not in payload and not path.is_absolute() and '..' not in path.parts
        payload[name] = data

    def file(name, path):
        add(name, Path(path).read_bytes())

    file('00_START_HERE.md', ROOT / 'docs/presentation/LEAFLAB_FLOWERS_FOCUS_START_HERE_20261102.md')
    file('Presentation/' + PPT, DOWNLOADS / PPT)
    file('Presentation/' + PREVIEW, DOWNLOADS / PREVIEW)
    pdf_proofs = []
    for folder, name, pages in PDFS:
        proof = strict_json((PRIVATE / (Path(name).stem + '.json')).read_bytes())
        source = Path(proof['source'])
        if not source.is_absolute():
            source = ROOT / source
        data = (ROOT / 'output/pdf' / name).read_bytes()
        assert sha(data) == proof['sha256'] and len(data) == proof['bytes']
        assert sha(source.read_bytes()) == proof['source_sha256']
        assert not proof['missing_blocks'] and proof['out_of_page_characters'] == 0
        assert proof['pages'] == pages == len(PdfReader(io.BytesIO(data)).pages)
        add(folder + '/' + name, data)
        file(folder + '/' + source.name, source)
        pdf_proofs.append({k: proof[k] for k in ['sha256', 'bytes', 'pages', 'checked_source_blocks', 'missing_blocks', 'out_of_page_characters']})
        pdf_proofs[-1].update(file=folder + '/' + name, visual_review='Main inspected every final rendered page; no material clipping, overlap or missing content observed.')
    assert sum(p['pages'] for p in pdf_proofs) == 37
    assert sum(p['checked_source_blocks'] for p in pdf_proofs) == 515
    file('Shared/LEAFLAB_FLOWERS_FOCUS_NARRATION_20261102.md', owner['narration'])
    for name in EVIDENCE:
        file('Evidence/' + name, ROOT / 'docs/research' / name)
    add('Evidence/INDEX.md', ('# Existing source reports\n\nThe current 32-slide deck and scripts govern the speaking order. These source reports preserve the original research scopes. The official test and later exposed-validation studies are separate; historical operational instructions in reports are not new tasks.\n\n' + '\n'.join(f'- {name}' for name in EVIDENCE) + '\n').encode())
    with ZipFile(DOWNLOADS / 'LeafLab_Demo_Presentation_Update_2026-11-02.zip') as archive:
        names = [n for n in archive.namelist() if n.startswith('LeafLab_Update_2026-11-02/fonts/') and not n.endswith('/')]
        assert len(names) == 8
        for name in names:
            add('Fonts/' + Path(name).name, archive.read(name))
    diagrams = Path('/Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031/illustrated/assets')
    for name in ['03_compact_model.svg', '04_teaching_recipes.svg', '05_fair_comparison.svg']:
        file('Diagrams/' + name, diagrams / name)
    for name in ['demo-whole-completed.png', 'demo-paint-final.png', 'demo-inputs.png']:
        file('Browser checks/' + name, ROOT / 'tmp/pdfs/flowers-focus-20261102' / name)
    add('Browser checks/README.md', b'# Actual browser observations\n\nThese are real local application screenshots from the 2 November check, not designed mockups. The painted trial was a fresh paired CPU input and produced an unfavorable change; it was retained. The full demo guide explains this observation and its limits. Screenshots do not establish general accuracy.\n')
    verification = {
        'edition': 'Flowers Focus 2026-11-02', 'verified_at_utc': datetime.now(timezone.utc).isoformat(),
        'presentation': {'file': 'Presentation/' + PPT, 'sha256': owner['finalSha256'], 'slides': 32,
            'hidden_slides': 0, 'synchronized_notes': 32, 'native_tables': 8, 'native_charts_with_workbook': 1,
            'author_review': 'All 32 full-size final slide renders visually reviewed.',
            'main_review': 'Both full-deck montages reviewed; desktop PowerPoint opened without repair. Slides 1, 6, 7, 8, 9, 17, 23, 25, 29, 30, 31 and 32 inspected in native slide show. This is not a new native review of all 32 slides.',
            'editable': 'Native text, shapes, tables and chart; separate photographs. Not flattened slides.',
            'preview': '32-page image-rendered reference PDF. Edit the PPTX, not the preview.',
            'source_44_slide_deck_unchanged': True},
        'reading_pdfs': pdf_proofs, 'reading_pdf_pages': 37, 'pacing': owner['pacing'],
        'browser': {'entry': 'http://127.0.0.1:53800/demo', 'task_space': 3,
            'covered': ['Flowers default', 'available model identity', 'source library change and return', 'exact whole/crop/paint loading', 'one explicit fresh painted input', 'Compare changes', 'actual ten-view geometry and branch scores', 'Response Reel play/pause/scrub', 'whole-study return', 'all seven full-page tools', 'reduced motion', 'legacy Tomato access', 'Tile Lab initial/restored layout and deliberate swap'],
            'fresh_input_request_id': 'fcfc0a85965b4d0da09c32fbcc124af9',
            'fresh_input_sha256': '84acc011c927cd09576bb2fb9ddba33a118b7006da10d0316522405a2d2ec0bf',
            'student_forwards': 2, 'teacher_forwards': 0, 'adverse_outcome_retained': True,
            'remaining_input_allowance_at_final_check': 25, 'total_allowance': 128,
            'service_restarted': False, 'previous_user_tabs_untouched': True},
        'tests': {'flowers_manifest': 8, 'native_package_helpers': 5, 'pdf_helpers': 4,
                  'workshop_presenter': 618, 'all_passed': True},
        'not_performed': ['new training', 'GPU operation', 'model download', 'server restart', 'allowance reset or extension', 'GitHub push'],
        'remaining_human_checks': ['Timed three-member rehearsal including real demo', 'Physical projector readability', 'Actual names and contribution attribution', 'PowerPoint New Slide/Reset if editing template layouts'],
        'review_boundary': 'Internal engineering and AI visual checks, not independent scientific approval or human acceptance.',
    }
    add('VERIFICATION.json', json_bytes(verification))
    links = [('Editable presentation', 'Presentation/' + PPT), ('Slide preview PDF', 'Presentation/' + PREVIEW)]
    links += [(folder, folder + '/' + name) for folder, name, _ in PDFS[:3]]
    links += [(f'Member {n} script', f'Member Scripts/LeafLab_Member_{n}_Flowers_Focus_Script_2026-11-02.pdf') for n in (1, 2, 3)]
    items = ''.join(f'<a href="{html.escape(path, quote=True)}">{html.escape(label)} <span>↗</span></a>' for label, path in links)
    landing = f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LeafLab · Flowers Focus</title><style>body{{margin:0;background:#f5f2e9;color:#173d32;font:18px/1.6 system-ui,sans-serif}}main{{max-width:980px;margin:auto;padding:64px 32px}}header{{border-bottom:1px solid #b7c4b5;padding-bottom:28px}}h1{{font:64px/1.05 Georgia,serif;margin:12px 0 24px}}.tag{{letter-spacing:.12em;font-size:13px;text-transform:uppercase}}.grid{{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:32px 0}}a{{color:inherit}}.grid a{{padding:20px;background:#fffdf7;border:1px solid #c9d0c3;text-decoration:none}}.grid span{{float:right}}.story{{background:#e8dff0;padding:22px 28px;margin:32px 0}}small{{color:#536d60}}@media(max-width:650px){{.grid{{grid-template-columns:1fr}}h1{{font-size:44px}}}}</style><main><header><p class="tag">2 November 2026 · 32 editable slides · 3 presenters</p><h1>LeafLab<br>Flowers Focus</h1><p>Better teaching for the same compact flower recognizer.</p></header><div class="story">Small student → teaching changes → complete test → hands-on image experiments.</div><div class="grid">{items}</div><h2>One matched set</h2><p>Use these scripts with this 32-slide deck. The planned 21–23 minutes includes the five-minute Flowers demo. Q&A stays separate.</p><p><a href="00_START_HERE.md">Complete reading and rehearsal instructions</a> · <a href="VERIFICATION.json">Verification record</a> · <a href="MANIFEST.json">File manifest</a></p><h2>The local demonstration</h2><p><a href="http://127.0.0.1:53800/demo">Open Flowers on the presentation laptop ↗</a></p><small>The local service and model assets must already be installed. This ZIP contains presentation material, not a portable model runtime. No new training is needed. The preview PDF is image-only; the PowerPoint remains editable. Fonts and licenses are included in Fonts.</small></main></html>'''
    add('START_HERE.html', landing.encode())
    manifest = {'scope': 'Every other payload member; archive hash is recorded outside the archive.',
                'files': [{'path': name, 'bytes': len(data), 'sha256': sha(data)} for name, data in sorted(payload.items())]}
    add('MANIFEST.json', json_bytes(manifest))
    for name, data in payload.items():
        if name.endswith('.json'):
            strict_json(data)
    for _, name, _ in PDFS:
        data = (ROOT / 'output/pdf' / name).read_bytes()
        with (DOWNLOADS / name).open('xb') as handle:
            handle.write(data)
        assert (DOWNLOADS / name).read_bytes() == data
    with ZipFile(ARCHIVE, 'x', compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for name, data in sorted(payload.items()):
            archive.writestr(PREFIX + name, data)
    with ZipFile(ARCHIVE) as archive:
        assert archive.testzip() is None and len(archive.namelist()) == len(payload)
        for name, data in payload.items():
            assert archive.read(PREFIX + name) == data
        for item in strict_json(archive.read(PREFIX + 'MANIFEST.json'))['files']:
            data = archive.read(PREFIX + item['path'])
            assert len(data) == item['bytes'] and sha(data) == item['sha256']
    final = {'archive': str(ARCHIVE), 'bytes': ARCHIVE.stat().st_size, 'sha256': sha(ARCHIVE.read_bytes()),
             'members': len(payload), 'manifest_verified_payloads': len(manifest['files']),
             'uncompressed_bytes': sum(map(len, payload.values())), 'all_bytes_read_back': True,
             'zip_crc_passed': True, 'strict_json_passed': True, 'verification': verification}
    with (PRIVATE / 'package-verification.json').open('xb') as handle:
        handle.write(json_bytes(final))
    print(json.dumps({key: value for key, value in final.items() if key != 'verification'}, indent=2))


if __name__ == '__main__':
    main()
