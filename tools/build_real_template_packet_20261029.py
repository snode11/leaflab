"""Stream one bounded, read-back-verified template brief from existing assets."""

import hashlib
import html
import io
import json
import re
import sys
import zipfile
from pathlib import Path, PurePosixPath

from PIL import Image


REPO = Path('/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification')
ROOT = Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029')
RENDERS = Path('/Users/virayatta/Library/Application Support/Codex/artifact-sessions/exports/latest/b3e1fdaee68782c8ebc21100d7bd1d2bab484cebe8a7df5751204db09d4e6301')
OUT = Path('/Users/virayatta/Downloads/LeafLab_Real_PowerPoint_Template_Expert_Pack_2026-10-29.zip')
REPORT = REPO / 'docs/presentation/template-expert-20261029/verification.json'
PREFIX = 'LeafLab_Real_Template_Expert_Pack/'
CHANGED = {4, 5, 6, 13, 15, 16, 17, 18, 19, 20, 22, 23, 25, 28, 29, 30, 31, 32, 33, 34, 37, 40}
LIMIT = 134217728
ASSETS = Path('/Users/virayatta/Library/Application Support/LeafLab-Presenter-Live-20261029-final/demo/assets')


def strict_load(data):
    def pairs(rows):
        result = {}
        for key, value in rows:
            if key in result:
                raise ValueError('Duplicate JSON key: ' + key)
            result[key] = value
        return result
    def bad_constant(value):
        raise ValueError('Non-finite JSON: ' + value)
    return json.loads(data, object_pairs_hook=pairs, parse_constant=bad_constant)


def gallery():
    sections = []
    for n in range(1, 41):
        sections.append(f'''<section id="slide-{n:02d}"><h2>{n:02d} {'Main slide' if n < 35 else 'Hidden backup'}</h2>
<div class="pair"><figure><figcaption>SUPPLIED VISUAL AUTHORITY</figcaption><a href="reference/page-{n:02d}.webp"><img loading="lazy" src="reference/page-{n:02d}.webp" alt="Expert visual reference {n}"></a></figure>
<figure><figcaption>CURRENT BUILD — USER REJECTED STYLE</figcaption><a href="current/slide-{n:02d}.png"><img loading="lazy" src="current/slide-{n:02d}.png" alt="Current rejected reconstruction {n}"></a></figure></div>
<p><a href="content/slide-specs/{n:02d}.md">Original composition, text and source specification</a> · <a href="#top">Back to index</a></p></section>''')
    links = ' '.join(f'<a href="#slide-{n:02d}">{n:02d}</a>' for n in range(1, 41))
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>LeafLab — real PowerPoint template commission</title><style>
body{{margin:32px auto;padding:0 24px;max-width:1650px;background:#f7f5ef;color:#173c31;font:17px/1.5 system-ui,sans-serif}}h1,h2{{font-family:Georgia,serif}}h1{{font-size:38px}}a{{color:#4c3f70}}nav a{{display:inline-block;margin:4px 10px 4px 0}}section{{margin:48px 0;border-top:1px solid #c5cbbf;padding-top:12px}}.pair{{display:grid;grid-template-columns:1fr 1fr;gap:24px}}figure{{margin:0}}figcaption{{font-size:12px;font-weight:700;letter-spacing:.06em;margin:10px 0}}img{{width:100%;height:auto;display:block}}.notice{{border-left:4px solid #ae4c35;padding-left:18px}}@media(max-width:800px){{.pair{{grid-template-columns:1fr}}}}</style>
<header id="top"><h1>LeafLab: build the actual template</h1><p class="notice">This is a design commission, not a finished template. The supplied concepts are the visual reference. The current saved deck is rejected for appearance. File/data checks did not establish visual acceptance.</p>
<p>Read <a href="00_SEND_TO_EXPERT.md">the short expert request</a>, <a href="01_TEMPLATE_BRIEF.md">the complete brief</a> and <a href="02_ACCEPTANCE_CHECKLIST.md">acceptance checklist</a>. Required output: editable .potx and .pptx with real masters/layouts.</p>
<p>Start with proof slides 01 / 05 / 11 / 19 / 23 / 24 / 30 / 34. All forty visual references and current appearances follow, with no invented study data.</p>
<p><a href="content/PRESENTER_GUIDE.md">Presenter guide</a> · <a href="content/REFINED_CONTENT_AND_NOTES.json">Corrected content and scripts</a> · <a href="content/ACTUAL_SAVED_DECK.json">Native source snapshot, not PPTX</a> · <a href="content/DATA_BINDINGS.json">Exact evidence bindings</a> · <a href="content/PHOTO_ASSET_MAP.json">Authentic photo bytes, slide mapping and rights</a></p><nav>{links}</nav></header>
{''.join(sections)}<footer>Private educational design review. No model weights, datasets, credentials or new training. Current live Page47 and demo are unchanged.</footer></html>'''.encode()


def main():
    revise = sys.argv[1:] == ['--revise-owned']
    prior = None
    if OUT.exists() or REPORT.exists():
        if not revise or not (OUT.is_file() and REPORT.is_file()):
            raise FileExistsError('Refusing to overwrite an existing packet/report; inspect it first')
        prior = strict_load(REPORT.read_bytes())
        if prior['path'] != str(OUT) or hashlib.sha256(OUT.read_bytes()).hexdigest() != prior['archive_sha256']:
            raise ValueError('Existing archive changed; refusing to replace it')
    elif revise:
        raise ValueError('No verified task-owned packet to revise')
    target = OUT.with_suffix('.building.zip') if revise else OUT
    if target.exists():
        raise FileExistsError('Inspect existing partial package before recovery')
    entries = {}
    def file(name, path):
        path = Path(path)
        if path.is_symlink() or not path.is_file():
            raise ValueError('Expected regular canonical source: ' + str(path))
        entries[name] = path
    brief = REPO / 'docs/presentation/template-expert-20261029'
    for name in ['00_SEND_TO_EXPERT.md', '01_TEMPLATE_BRIEF.md', '02_ACCEPTANCE_CHECKLIST.md']:
        file(name, brief / name)
    for n in range(1, 41):
        file(f'reference/page-{n:02d}.webp', ROOT / f'exact-expert-artwork/page-{n:02d}.webp')
        file(f'current/slide-{n:02d}.png', RENDERS / (f'refined-{n:02d}.png' if n in CHANGED else f'slide-{n}.png'))
        file(f'content/slide-specs/{n:02d}.md', ROOT / f'source-reference/slide-specs/{n:02d}.md')
    for name, path in {
        'content/REFINED_CONTENT_AND_NOTES.json': REPO / 'docs/presentation/refinement-20261029.json',
        'content/ACTUAL_SAVED_DECK.json': ROOT / 'presentation-refined-saved.json',
        'content/PRESENTER_GUIDE.md': ROOT / 'LEAFLAB_PRESENTER_GUIDE_20261029.md',
        'content/DATA_BINDINGS.json': ROOT / 'source-reference/DATA_BINDINGS.json',
    }.items():
        file(name, path)
    overview = 'flowers-separate-retained-view-0.png'
    captures = [f'flowers-separate-retained-view-{j}.png' for j in range(10)]
    photo_bindings = {
        1: ['tomato-t013-original.jpg', overview], 2: [overview],
        3: [overview, 'flowers-separate-retained-view-5.png'],
        4: ['tomato-t013-original.jpg', 'tomato-t013-crop.png'],
        5: ['tomato-t007-original.jpg', 'flowers-74.jpg'],
        7: captures, 8: [overview], 9: captures, 10: captures,
        30: ['tomato-public-eppo-3022.jpg'],
        32: ['tomato-t013-original.jpg', 'flowers-74.jpg'], 34: [overview],
    }
    saved = strict_load((ROOT / 'presentation-refined-saved.json').read_bytes())
    photo_sources = strict_load((ROOT / 'photos.json').read_bytes())
    provenance = []
    for n in range(1, 41):
        spec = (ROOT / f'source-reference/slide-specs/{n:02d}.md').read_text()
        for raw in re.findall(r'```json\s*\n(.*?)\n```', spec, re.S):
            item = strict_load(raw)
            if all(k in item for k in ['path', 'sha256', 'rights']):
                provenance.append({'spec': f'content/slide-specs/{n:02d}.md', **item})
    photo_map = {'saved_sequence': 47, 'scope': 'Existing authentic retained runtime photo/capture bytes, not generated concepts',
                 'assets': [], 'slide_bindings': []}
    for name in sorted({name for files in photo_bindings.values() for name in files}):
        p = ASSETS / name
        metadata = photo_sources['demo/assets/' + name]
        raw = p.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        if len(raw) != metadata['bytes'] or sha != metadata['sha256']:
            raise ValueError('Canonical retained photo changed: ' + name)
        archive_path = 'assets/photos/' + name
        file(archive_path, p)
        matches = [row for row in provenance if row['sha256'] == sha]
        semantic = [row for row in provenance if name.endswith(PurePosixPath(row['path']).name)]
        source_records = matches or semantic
        rights = sorted({row['rights'] for row in source_records}) or [
            'Private educational design review of the existing retained asset; publisher/public redistribution permission is not established by this packet.']
        photo_map['assets'].append({'path': archive_path, 'bytes': len(raw), 'sha256': sha, 'rights': rights,
                                   'source_records': source_records, 'hash_identical_to_concept_source_record': bool(matches),
                                   'unresolved_provenance': None if matches else 'Retained runtime asset is supplied exactly as used. No hash-identical concept-source record was found; do not claim original publisher-byte identity or public rights.'})
    for n, slide in enumerate(saved, 1):
        names = photo_bindings.get(n, [])
        if len(names) != len(slide['images']):
            raise ValueError('Saved photo-instance mapping changed on slide ' + str(n))
        photo_map['slide_bindings'].append({'slide': n, 'images': [
            {'native_image_id': image['aid'], 'file': 'assets/photos/' + name,
             'alt': image['alt'], 'native_frame': image['frame']}
            for image, name in zip(slide['images'], names)]})
    entries['content/PHOTO_ASSET_MAP.json'] = json.dumps(photo_map, indent=2, ensure_ascii=False, allow_nan=False).encode()
    for name in ['IBM-Plex-Mono-OFL.txt', 'Instrument-Sans-OFL.txt', 'Instrument-Serif-OFL.txt',
                 'ibm-plex-mono-latin.woff2', 'ibm-plex-mono-medium-latin.woff2', 'instrument-sans-latin.woff2',
                 'instrument-serif-italic-latin.woff2', 'instrument-serif-latin.woff2']:
        file('assets/fonts/' + name, ASSETS / 'fonts' / name)
    entries['START_HERE.html'] = gallery()
    source_bytes = sum(v.stat().st_size if isinstance(v, Path) else len(v) for v in entries.values())
    if source_bytes * 2 > LIMIT:
        raise ValueError('Payload/transport bound exceeds the admitted write budget')
    manifest = {'version': 1, 'source_page': 'page_46316f3b9d8c819193df74874139f705', 'saved_sequence': 47,
                'is_finished_template': False, 'current_style_accepted': False, 'source_pptx_export': 'timed_out_no_file', 'payloads': []}
    with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, source in entries.items():
            rel = PurePosixPath(name)
            if rel.is_absolute() or '..' in rel.parts:
                raise ValueError('Unsafe archive name')
            payload = source.read_bytes() if isinstance(source, Path) else source
            if name.endswith('.json'):
                strict_load(payload)
            z.writestr(PREFIX + name, payload)
            manifest['payloads'].append({'path': name, 'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()})
        z.writestr(PREFIX + 'MANIFEST.json', json.dumps(manifest, indent=2, allow_nan=False).encode())
    images = jsons = links = 0
    with zipfile.ZipFile(target) as z:
        if z.testzip() is not None:
            raise ValueError('ZIP CRC failed')
        names = set(z.namelist())
        if len(names) != len(z.infolist()):
            raise ValueError('Duplicate archive entry')
        for row in manifest['payloads']:
            payload = z.read(PREFIX + row['path'])
            if len(payload) != row['bytes'] or hashlib.sha256(payload).hexdigest() != row['sha256']:
                raise ValueError('Readback mismatch: ' + row['path'])
            if row['path'].endswith(('.webp', '.png', '.jpg', '.jpeg')):
                with Image.open(io.BytesIO(payload)) as im:
                    im.load()
                images += 1
            if row['path'].endswith('.json'):
                strict_load(payload)
                jsons += 1
        for href in re.findall(r'(?:href|src)="([^"]+)"', z.read(PREFIX + 'START_HERE.html').decode()):
            if href.startswith('#'):
                continue
            if PREFIX + html.unescape(href) not in names:
                raise ValueError('Unresolved gallery link: ' + href)
            links += 1
        strict_load(z.read(PREFIX + 'MANIFEST.json'))
    if revise:
        target.replace(OUT)
    report = {'path': str(OUT), 'archive_bytes': OUT.stat().st_size, 'archive_sha256': hashlib.sha256(OUT.read_bytes()).hexdigest(),
              'members': len(manifest['payloads']) + 1, 'payload_bytes': source_bytes, 'images_fully_decoded': images,
              'strict_json_including_manifest': jsons + 1, 'relative_gallery_links': links, 'readback_matches': len(manifest['payloads']),
              'source_sequence': 47, 'live_deck_changed': False, 'demo_changed': False, 'finished_template': False,
              'new_training': False, 'source_pptx_present': False,
              'authentic_photo_files': len(photo_map['assets']), 'mapped_photo_instances': sum(len(s['images']) for s in photo_map['slide_bindings']),
              'review': 'Existing Presentation identified missing reusable photos; Main included all15 actual files,44-instance source/rights mapping and font licenses. Main verifies correction; no second reviewer acceptance claimed.',
              'replaced_owned_undelivered_archive_sha256': prior['archive_sha256'] if prior else None}
    REPORT.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
