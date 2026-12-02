"""Read-only source collection for an external template commission. No PPT editing."""
from datetime import datetime, timezone
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
import json
import posixpath
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
DOWNLOADS = Path('/Users/virayatta/Downloads')
BRIEF = ROOT / 'docs/presentation/theme_expert_20261103'
RENDERS = Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.flower-lab-coherent-checked-20261103')
BROWSER = Path('/Users/virayatta/Library/Application Support/LeafLab-Flower-Lab-Team-Pack-20261103/browser')
ARCHIVE = DOWNLOADS / 'LeafLab_PPT_Theme_Expert_Pack_2026-11-03.zip'
PROMPT = DOWNLOADS / 'LeafLab_PPT_Theme_Expert_Prompt_2026-11-03.md'
PREFIX = 'LeafLab_PPT_Theme_Expert_2026-11-03/'
PROOF_PAGES = [1, 5, 8, 18, 23, 25, 28, 30]
PPT = DOWNLOADS / 'LeafLab_Flower_Lab_32_Slides_2026-11-03.pptx'
EXPECTED_PPT = 'd8aa4370e4c105c09d2140952b0f020cfe4933d6fffefec51b428f1ba67d44d2'
NS = {'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
      'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
      'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}


def digest(data):
    return sha256(data).hexdigest()


def js(data):
    return (json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode()


def main():
    for p in [ARCHIVE, PROMPT]:
        if p.exists():
            raise FileExistsError(f'Inspect existing output, never overwrite: {p}')
    source_bytes = PPT.read_bytes()
    assert digest(source_bytes) == EXPECTED_PPT
    payload = {}

    def add(name, data):
        p = PurePosixPath(name)
        assert name not in payload and not p.is_absolute() and '..' not in p.parts
        payload[name] = data

    def file(name, source):
        add(name, Path(source).read_bytes())

    for name in ['README.md', '00_EXPERT_PROMPT.md', '01_DESIGN_BRIEF.md', '02_SCIENTIFIC_LOCKS.md']:
        file(name, BRIEF / name)
    add('Current/' + PPT.name, source_bytes)
    file('Current/LeafLab_Flower_Lab_32_Slides_2026-11-03_Preview.pdf', DOWNLOADS / 'LeafLab_Flower_Lab_32_Slides_2026-11-03_Preview.pdf')
    for name in ['pdf-montage-01-16.png', 'pdf-montage-17-32.png']:
        file('Current/' + name, RENDERS / name)
    for n in PROOF_PAGES:
        file(f'Current/Proof-pages/{n:02d}.png', RENDERS / 'pdf-rendered' / f'page-{n:02d}.png')

    with ZipFile(PPT) as z:
        assert z.testzip() is None
        root = ET.fromstring(z.read('ppt/presentation.xml'))
        rels = {r.attrib['Id']: r.attrib['Target'] for r in ET.fromstring(z.read('ppt/_rels/presentation.xml.rels'))}
        slide_map = []
        for n, node in enumerate(root.find('p:sldIdLst', NS), 1):
            target = rels[node.attrib['{' + NS['r'] + '}id']]
            target = target.lstrip('/') if target.startswith('/') else posixpath.normpath('ppt/' + target)
            slide = ET.fromstring(z.read(target))
            texts = [t.text for t in slide.findall('.//a:t', NS) if t.text and t.text.strip()]
            assert slide.attrib.get('show', '1') != '0'
            slide_map.append({'page': n, 'part': target, 'title': next(t for t in texts if not t.isdigit()),
                              'proof_requested': n in PROOF_PAGES})
        assert len(slide_map) == 32
        add('Current/SLIDE_MAP.json', js({'note': 'Visible presentation order governs page numbers; OOXML filenames are not consecutive.', 'slides': slide_map}))
        theme = ET.fromstring(z.read('ppt/theme/theme1.xml'))
        colors = {c.tag.split('}')[-1]: list(c)[0].attrib for c in theme.find('.//a:clrScheme', NS)}
        size = root.find('p:sldSz', NS)
        add('Current/EXISTING_THEME.json', js({'pptx_sha256': EXPECTED_PPT, 'canvas_emu': size.attrib,
            'canvas_inches': {'width': int(size.attrib['cx']) / 914400, 'height': int(size.attrib['cy']) / 914400},
            'colors': colors, 'heading_font': 'Instrument Serif', 'body_font': 'Instrument Sans',
            'role': 'Existing identity to improve, not a requirement to copy every layout.'}))

    source_zip = DOWNLOADS / 'LeafLab_Editable_Template_Proof_Pack_2026-10-29.zip'
    old = 'LeafLab_Proof_2026-10-29/'
    with ZipFile(source_zip) as z:
        assert z.testzip() is None
        for name in ['LeafLab_Editable_Template.potx', 'LeafLab_8_Slide_Proof.pptx',
                     'LeafLab_8_Slide_Proof.pdf', 'LeafLab_Master_and_Layout_Guide.pdf']:
            add('References/Original-expert-template/' + name, z.read(old + name))
        for n in [1, 5, 11, 19, 23, 24, 34]:
            add(f'References/Generated/old-page-{n:02d}.webp', z.read(old + f'reference/page-{n:02d}.webp'))
        font_names = [n for n in z.namelist() if n.startswith(old + 'fonts/') and not n.endswith('/')]
        assert len(font_names) == 8
        for name in font_names:
            add('Assets/Fonts/' + Path(name).name, z.read(name))
        selected = ['assets/photos/flowers-74.jpg', 'assets/photos/flowers-separate-retained-view-0.png']
        provenance = json.loads(z.read(old + 'evidence/PHOTO_ASSET_MAP.json'))
        records = [a for a in provenance['assets'] if a['path'] in selected]
        assert len(records) == 2
        for record in records:
            data = z.read(old + record['path'])
            assert len(data) == record['bytes'] and digest(data) == record['sha256']
            add('Assets/Photos/' + Path(record['path']).name, data)
        add('Assets/PHOTO_PROVENANCE.json', js({'source': source_zip.name, 'scope': provenance['scope'],
            'note': 'Original records retained. Paths inside source_records describe earlier evidence; they are not promised local files in this theme pack.',
            'assets': records}))
    add('References/README.md', b'# Visual references only\n\nThe original editable template is a starting point, not the requested new design. Older slide numbers and Tomato content do not govern this Flowers-only edition. Generated boards are inspiration, not source photographs or numerical evidence. Current materials and the scientific locks take precedence.\n')

    files = ['LEAFLAB_FLOWER_LAB_NARRATION_20261103.md'] + [f'LeafLab_Member_{n}_Flower_Lab_Script_2026-11-03.md' for n in (1, 2, 3)]
    for name in files:
        file('Scripts/' + name, ROOT / 'docs/presentation' / name)
    for name in ['FLOWERS102_FINAL_TEST_FINDINGS.md', 'FLOWERS102_FINAL_TEST_METHODS.md',
                 'FLOWERS102_VIEW_TRANSFER_METHODS.md', 'FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md']:
        file('Evidence/' + name, ROOT / 'docs/research' / name)
    file('Demo/LEAFLAB_FLOWER_LAB_DEMO_GUIDE_20261103.md', ROOT / 'docs/presentation/LEAFLAB_FLOWER_LAB_DEMO_GUIDE_20261103.md')
    for name in ['whole.png', 'captures.png', 'study.png']:
        file('Demo/' + name, BROWSER / name)
    add('Demo/README.md', b'# Demo continuity reference\n\nActual current browser screenshots, not redesign proposals. Keep the app unchanged. The operating guide screenshot markers refer to the complete guide; this theme pack includes only three representative screens. Model weights, runtime and private outcome journal are intentionally absent.\n')

    cards = ''.join(f'<figure><a href="Current/Proof-pages/{n:02d}.png"><img src="Current/Proof-pages/{n:02d}.png" alt="Current slide {n:02d}"></a><figcaption>Current page {n:02d}</figcaption></figure>' for n in PROOF_PAGES)
    refs = ''.join(f'<a href="References/Generated/old-page-{n:02d}.webp">Old reference {n:02d}</a> ' for n in [1,5,11,19,23,24,34])
    html = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LeafLab · Better PPT Theme</title><style>body{margin:0;background:#f7f5ef;color:#173c31;font:18px/1.6 system-ui,sans-serif}main{max-width:1120px;margin:auto;padding:56px 32px}h1{font:58px/1.05 Georgia,serif}h2{font:32px Georgia,serif;margin-top:40px}a{color:#67497b}header{border-bottom:1px solid #b7c4b5;padding-bottom:24px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:22px}figure{margin:0}img{display:block;width:100%;border:1px solid #cbd1c7}figcaption{font-size:15px;padding-top:5px}.brief{padding:18px 24px;background:#e3d9ed}small{color:#53665a}@media(max-width:720px){.grid{grid-template-columns:1fr}h1{font-size:42px}}</style><main><header><p>EXTERNAL TEMPLATE COMMISSION · 3 NOVEMBER 2026</p><h1>A stronger theme for<br>LeafLab Flower Lab</h1><p>Improve the composition. Keep the research and short scripts intact.</p></header><p class="brief">Recommended starting direction: botanical editorial. Deliver a reusable editable template and eight real proof slides before rebuilding the full deck.</p><h2>Start here</h2><ol><li><a href="00_EXPERT_PROMPT.md">Expert prompt</a></li><li><a href="01_DESIGN_BRIEF.md">Design brief and eight proof requirements</a></li><li><a href="02_SCIENTIFIC_LOCKS.md">Scientific locks</a></li><li><a href="Current/LeafLab_Flower_Lab_32_Slides_2026-11-03_Preview.pdf">Current complete preview</a> and <a href="Current/LeafLab_Flower_Lab_32_Slides_2026-11-03.pptx">editable deck</a></li></ol><h2>The eight current pages to improve</h2>''' + '<div class="grid">' + cards + '</div><h2>Earlier visual inspiration</h2><p>' + refs + '''</p><p>Older generated concepts guide appearance only. Their page numbering and scientific labels do not supersede the current edition.</p><p><a href="References/Original-expert-template/LeafLab_Editable_Template.potx">Existing expert template</a> · <a href="References/Original-expert-template/LeafLab_Master_and_Layout_Guide.pdf">Existing master guide</a> · <a href="Current/SLIDE_MAP.json">Current 32-page map</a></p><h2>Brand continuity with the demo</h2><p><a href="Demo/whole.png">Image stage</a> · <a href="Demo/captures.png">Input inspection</a> · <a href="Demo/study.png">Complete study</a></p><small>This is an expert commissioning pack, not a newly redesigned presentation. No source deck or demo was changed. No model weights, caches, credentials or private runtime journal are included. See <a href="README.md">README</a> and <a href="MANIFEST.json">file hashes</a>.</small></main></html>'''
    add('START_HERE.html', html.encode())
    class Links(HTMLParser):
        def handle_starttag(self, tag, attrs):
            for k, value in attrs:
                if k in ('href', 'src') and value and '://' not in value and value != 'MANIFEST.json':
                    assert value in payload, value
    Links().feed(html)
    add('PACK_INFO.json', js({'created_utc': datetime.now(timezone.utc).isoformat(),
        'kind': 'External expert theme commission; no new slide design implemented',
        'current_pptx_sha256': EXPECTED_PPT, 'slide_count': 32, 'proof_pages': PROOF_PAGES,
        'reference_zip_crc_passed': True, 'demo_unchanged': True,
        'excluded': ['incomplete 40-page concept ZIP', 'model weights', 'caches', 'private outcome journal']}))
    manifest = {'files': [{'path': n, 'bytes': len(b), 'sha256': digest(b)} for n,b in sorted(payload.items())],
                'scope': 'All payloads except this manifest; archive checksum is reported separately.'}
    add('MANIFEST.json', js(manifest))
    with ZipFile(ARCHIVE, 'x', ZIP_DEFLATED, compresslevel=6) as z:
        for name, data in sorted(payload.items()):
            z.writestr(PREFIX + name, data)
    with ZipFile(ARCHIVE) as z:
        assert z.testzip() is None and len(z.namelist()) == len(payload)
        for name,data in payload.items():
            actual=z.read(PREFIX+name); assert actual == data
            if name.endswith('.json'):
                json.loads(actual, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
    with PROMPT.open('xb') as f:
        f.write(payload['00_EXPERT_PROMPT.md'])
    assert digest(PPT.read_bytes()) == EXPECTED_PPT
    assert ARCHIVE.stat().st_size < 35 * 1024 * 1024
    print(json.dumps({'archive': str(ARCHIVE), 'bytes': ARCHIVE.stat().st_size,
        'sha256': digest(ARCHIVE.read_bytes()), 'members': len(payload), 'manifest_files': len(manifest['files']),
        'all_payloads_read_back': True, 'links_passed': True, 'current_deck_unchanged': True,
        'prompt': str(PROMPT)}, indent=2))


if __name__ == '__main__':
    main()
