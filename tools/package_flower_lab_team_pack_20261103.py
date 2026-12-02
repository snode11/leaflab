"""Package the coherent edition after final visual/browser reviews; never overwrite."""
from datetime import datetime, timezone
import html
import io
from pathlib import Path, PurePosixPath
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

from pypdf import PdfReader
from package_flowers_focus_team_pack_20261102 import sha, strict_json, json_bytes, EVIDENCE

ROOT = Path(__file__).resolve().parents[1]
DOWNLOADS = Path('/Users/virayatta/Downloads')
PRIVATE = Path('/Users/virayatta/Library/Application Support/LeafLab-Flower-Lab-Team-Pack-20261103')
DECK = Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.flower-lab-coherent-checked-20261103')
PPT = 'LeafLab_Flower_Lab_32_Slides_2026-11-03.pptx'
PREVIEW = 'LeafLab_Flower_Lab_32_Slides_2026-11-03_Preview.pdf'
ARCHIVE = DOWNLOADS / 'LeafLab_Flower_Lab_Presentation_and_Team_Pack_2026-11-03.zip'
PREFIX = 'LeafLab_Flower_Lab_2026-11-03/'
PDFS = [
    ('Team Guide', 'LeafLab_Flower_Lab_Team_Guide_2026-11-03.pdf'),
    ('Q&A', 'LeafLab_Flower_Lab_QA_Preparation_2026-11-03.pdf'),
    ('Demo Guide', 'LeafLab_Flower_Lab_Demo_Guide_2026-11-03.pdf'),
] + [('Member Scripts', f'LeafLab_Member_{n}_Flower_Lab_Script_2026-11-03.pdf') for n in (1, 2, 3)]
SHOTS = ['whole', 'keep-remove', 'common-class', 'captures', 'branches', 'study']


def verify_deck():
    proof = strict_json((DECK / 'proof.json').read_bytes())
    review = strict_json((DECK / 'review-proof.json').read_bytes())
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
            node = ET.fromstring(archive.read(name))
            assert node.attrib.get('show', '1') != '0'
            tables += sum(1 for _ in node.iter('{http://schemas.openxmlformats.org/drawingml/2006/main}tbl'))
        assert tables == 8
        types = ET.fromstring(archive.read('[Content_Types].xml'))
        charts = [n.attrib['PartName'].lstrip('/') for n in types if n.attrib.get('ContentType') ==
                  'application/vnd.openxmlformats-officedocument.drawingml.chart+xml']
        assert len(charts) == 1 and 'ppt/embeddings/chart-data-snapshot-001.xlsx' in archive.namelist()
    assert len(PdfReader(DOWNLOADS / PREVIEW).pages) == 32
    return proof, review


def main():
    targets = [ARCHIVE, PRIVATE / 'package-verification.json'] + [DOWNLOADS / n for _, n in PDFS]
    for target in targets:
        if target.exists():
            raise FileExistsError(f'Inspect existing delivery; never overwrite: {target}')
    owner, review = verify_deck()
    checks = strict_json((PRIVATE / 'final-review.json').read_bytes())
    assert checks['status'] == 'verified' and checks['slides_reviewed'] == list(range(1, 33))
    assert checks['browser']['completed'] and not checks['browser']['new_inference']
    assert checks['tests']['failures'] == 0
    payload = {}

    def add(name, data):
        path = PurePosixPath(name)
        assert name not in payload and not path.is_absolute() and '..' not in path.parts
        payload[name] = data

    def file(name, path):
        add(name, Path(path).read_bytes())

    file('00_START_HERE.md', ROOT / 'docs/presentation/LEAFLAB_FLOWER_LAB_START_HERE_20261103.md')
    file('Presentation/' + PPT, DOWNLOADS / PPT)
    file('Presentation/' + PREVIEW, DOWNLOADS / PREVIEW)
    pdf_proofs = []
    for folder, name in PDFS:
        proof = strict_json((PRIVATE / (Path(name).stem + '.json')).read_bytes())
        source = Path(proof['source'])
        source = source if source.is_absolute() else ROOT / source
        data = (ROOT / 'output/pdf' / name).read_bytes()
        assert sha(data) == proof['sha256'] and len(data) == proof['bytes']
        assert sha(source.read_bytes()) == proof['source_sha256']
        assert not proof['missing_blocks'] and proof['out_of_page_characters'] == 0
        assert proof['pages'] == len(PdfReader(io.BytesIO(data)).pages)
        assert checks['pdf_review'][name]['pages'] == list(range(1, proof['pages'] + 1))
        assert checks['pdf_review'][name]['sha256'] == proof['sha256']
        for shot in proof.get('screenshots', []):
            assert sha(Path(shot['path']).read_bytes()) == shot['sha256']
        add(folder + '/' + name, data)
        file(folder + '/' + source.name, source)
        pdf_proofs.append({k: proof[k] for k in ['sha256', 'bytes', 'pages', 'checked_source_blocks', 'missing_blocks', 'out_of_page_characters']})
        pdf_proofs[-1]['file'] = folder + '/' + name
    file('Shared/LEAFLAB_FLOWER_LAB_NARRATION_20261103.md', owner['narration'])
    for name in EVIDENCE:
        file('Evidence/' + name, ROOT / 'docs/research' / name)
    add('Evidence/INDEX.md', ('# Retained source reports\n\nThe current deck and scripts govern speaking order. Official-test evidence and exposed-validation follow-ups stay separate. Historic operational instructions are not new tasks.\n\n' + '\n'.join(f'- {n}' for n in EVIDENCE) + '\n').encode())
    with ZipFile(DOWNLOADS / 'LeafLab_Demo_Presentation_Update_2026-11-02.zip') as archive:
        names = [n for n in archive.namelist() if n.startswith('LeafLab_Update_2026-11-02/fonts/') and not n.endswith('/')]
        assert len(names) == 8
        for name in names:
            add('Fonts/' + Path(name).name, archive.read(name))
    diagrams = Path('/Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031/illustrated/assets')
    for name in ['03_compact_model.svg', '04_teaching_recipes.svg', '05_fair_comparison.svg']:
        file('Diagrams/' + name, diagrams / name)
    for name in SHOTS:
        file('Browser checks/' + name + '.png', PRIVATE / 'browser' / (name + '.png'))
    add('Browser checks/README.md', b'# Actual browser checks\n\nReal application screenshots from 3 November, not mockups. This release used exact previously measured responses; no new inference, training or model download. The screenshots illustrate selected input behavior, not general accuracy.\n')
    verification = {
        'edition': 'Flower Lab 2026-11-03', 'verified_at_utc': datetime.now(timezone.utc).isoformat(),
        'presentation': {'file': 'Presentation/' + PPT, 'sha256': owner['finalSha256'],
            'slides': 32, 'hidden_slides': 0, 'synchronized_notes': 32,
            'native_tables': 8, 'native_charts_with_workbook': 1,
            'editable': 'Native text, shapes, tables and chart; photographs remain separate. Not flattened slides.',
            'preview': 'Image-rendered PDF. Edit the PPTX, not the preview.',
            'visual_review': checks['presentation_review'], 'previous_editions_preserved': True},
        'reading_pdfs': pdf_proofs, 'reading_pdf_pages': sum(p['pages'] for p in pdf_proofs),
        'pacing': owner['pacing'], 'browser': checks['browser'], 'tests': checks['tests'],
        'review_boundary': 'Internal engineering and AI visual checks, not independent scientific approval or human acceptance.',
        'remaining_human_checks': ['Timed three-member rehearsal with the actual demo', 'Physical projector readability',
            'Actual names and contribution attribution', 'Native PowerPoint editing and New Slide/Reset after changes'],
        'not_performed': ['new training', 'new inference', 'GPU operation', 'model download', 'service restart',
            'allowance reset', 'GitHub push'],
    }
    add('VERIFICATION.json', json_bytes(verification))
    links = [('Editable presentation', 'Presentation/' + PPT), ('Slide preview PDF', 'Presentation/' + PREVIEW)]
    links += [(folder, folder + '/' + name) for folder, name in PDFS[:3]]
    links += [(f'Member {n} script', f'Member Scripts/LeafLab_Member_{n}_Flower_Lab_Script_2026-11-03.pdf') for n in (1, 2, 3)]
    items = ''.join(f'<a href="{html.escape(path, quote=True)}">{html.escape(label)} <span>↗</span></a>' for label, path in links)
    landing = f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LeafLab · Flower Lab</title><style>body{{margin:0;background:#f5f2e9;color:#173d32;font:18px/1.6 system-ui,sans-serif}}main{{max-width:980px;margin:auto;padding:64px 32px}}header{{border-bottom:1px solid #b7c4b5;padding-bottom:28px}}h1{{font:64px/1.05 Georgia,serif;margin:12px 0 24px}}.tag{{letter-spacing:.12em;font-size:13px;text-transform:uppercase}}.grid{{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:32px 0}}a{{color:inherit}}.grid a{{padding:20px;background:#fffdf7;border:1px solid #c9d0c3;text-decoration:none}}.grid span{{float:right}}.story{{background:#e8dff0;padding:22px 28px;margin:32px 0}}small{{color:#536d60}}@media(max-width:650px){{.grid{{grid-template-columns:1fr}}h1{{font-size:44px}}}}</style><main><header><p class="tag">3 November 2026 · 32 editable slides · 3 presenters</p><h1>LeafLab<br>Flower Lab</h1><p>Better teaching for the same compact flower recognizer.</p></header><div class="story">Same compact architecture → different teaching → complete test → change an image → inspect both answers.</div><div class="grid">{items}</div><h2>One matched edition</h2><p>The scripts and five-minute demo guide match this 32-slide deck. The planned 21–23-minute talk includes the demo; Q&A stays separate.</p><p><a href="00_START_HERE.md">Reading and rehearsal instructions</a> · <a href="VERIFICATION.json">Verification record</a> · <a href="MANIFEST.json">File manifest</a></p><h2>Image experiments, not a button tour</h2><p>Crop, Keep / Remove and Pixel Reveal change information. Region Scanner and Zoom Ladder explore position and scale. Tile Lab and Stress test alter arrangement or image quality. Response Reel keeps the outcomes; Pull apart opens the captured inputs and branch calculation.</p><p><a href="http://127.0.0.1:53800/flower-lab">Open Flower Lab on the presentation laptop ↗</a></p><small>The local service and model assets must already be installed. This pack contains presentation materials, not model weights or a portable inference runtime. New training is not needed. Fonts and licenses are included. Human rehearsal and projector checks remain necessary.</small></main></html>'''
    add('START_HERE.html', landing.encode())
    manifest = {'scope': 'Every other payload member; ZIP hash is recorded outside the archive.',
        'files': [{'path': n, 'bytes': len(d), 'sha256': sha(d)} for n, d in sorted(payload.items())]}
    add('MANIFEST.json', json_bytes(manifest))
    for name, data in payload.items():
        if name.endswith('.json'):
            strict_json(data)
    for _, name in PDFS:
        data = (ROOT / 'output/pdf' / name).read_bytes()
        with (DOWNLOADS / name).open('xb') as handle:
            handle.write(data)
        assert (DOWNLOADS / name).read_bytes() == data
    with ZipFile(ARCHIVE, 'x', compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for name, data in sorted(payload.items()):
            archive.writestr(PREFIX + name, data)
    with ZipFile(ARCHIVE) as archive:
        assert archive.testzip() is None and len(archive.namelist()) == len(payload)
        for item in manifest['files']:
            data = archive.read(PREFIX + item['path'])
            assert len(data) == item['bytes'] and sha(data) == item['sha256']
        assert archive.read(PREFIX + 'MANIFEST.json') == payload['MANIFEST.json']
    final = {'archive': str(ARCHIVE), 'bytes': ARCHIVE.stat().st_size, 'sha256': sha(ARCHIVE.read_bytes()),
        'members': len(payload), 'manifest_verified_payloads': len(manifest['files']),
        'uncompressed_bytes': sum(map(len, payload.values())), 'all_bytes_read_back': True,
        'zip_crc_passed': True, 'strict_json_passed': True, 'verification': verification}
    with (PRIVATE / 'package-verification.json').open('xb') as handle:
        handle.write(json_bytes(final))
    print(__import__('json').dumps({k: v for k, v in final.items() if k != 'verification'}, indent=2))


if __name__ == '__main__':
    main()
