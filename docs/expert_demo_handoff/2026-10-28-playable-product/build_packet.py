"""Create one bounded, source-backed expert commission without an expanded tree."""
import hashlib
import html
import io
import json
import re
import stat
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
BRIEFS = Path(__file__).resolve().parent
DOWNLOADS = Path('/Users/virayatta/Downloads')
NAME = 'LeafLab_Image_First_Expert_Commission_2026-10-28'
DEST = DOWNLOADS / (NAME + '.zip')
OLD = DOWNLOADS / 'LeafLab_Whole_Demo_Expert_Pack_2026-10-28.zip'
STUDIO = DOWNLOADS / 'LeafLab_Presentation_Studio_2026-10-28.zip'
CURRENT = Path('/Users/virayatta/Library/Application Support/LeafLab-VisibleSelection-20261028')
REVIEW = Path('/Users/virayatta/Library/Application Support/LeafLab-PresentationStudio-Review-20261028')
payload = {}
origins = {}


def add(name, data, origin):
    p = PurePosixPath(name)
    assert not p.is_absolute() and '..' not in p.parts and '\\' not in name
    assert name not in payload, name
    assert len(data) <= 8 * 1024 * 1024, name
    payload[name] = data
    origins[name] = origin


def local(name, path, source):
    assert path.is_file() and not path.is_symlink(), str(path)
    add(name, path.read_bytes(), source)


def strict_load(data):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate JSON key: ' + key)
            result[key] = value
        return result
    return json.loads(data, object_pairs_hook=pairs,
                      parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))


for video in ('LeafLab_Walkthrough.mp4', 'LeafLab_Walkthrough_60s.mp4'):
    local('reference-videos/' + video, DOWNLOADS/video, 'User-supplied rejected walkthrough; unchanged original')

for p in sorted(BRIEFS.glob('[0-9][0-9]_*.md')):
    local(p.name, p, 'Main authored commission; 28 October 2026')

with zipfile.ZipFile(OLD) as old:
    prefix = 'LeafLab_Whole_Demo_Expert_Pack_2026-10-28/'
    for item in old.infolist():
        name = item.filename.removeprefix(prefix)
        if name.startswith(('evidence/frozen-source-data/', 'evidence/reports/')):
            add(name, old.read(item), 'Earlier verified whole-demo packet: ' + name)
        elif name in ('evidence/feature-transfer/analysis.json',
                      'evidence/feature-transfer/feature-transfer-report.md',
                      'evidence/PRIOR_ASSET_ATTRIBUTION_INDEX.csv'):
            add(name, old.read(item), 'Earlier verified whole-demo packet: ' + name)
        elif name.startswith('replay/teaching/'):
            add('evidence/changed-records/' + PurePosixPath(name).name,
                old.read(item), 'Earlier captured exact-record export: ' + name)
    old_screens = {
        '01-current-opening.png': 'a090-tomato-opening.png',
        '02-current-tomato-reveal.png': 'a090-tomato-reveal.png',
        '05-current-flowers-study.png': 'a090-flowers-comparison.png',
        '06-current-flowers-loss-detail.png': 'a090-loss-detail.png',
    }
    for old_name, new_name in old_screens.items():
        add('screenshots/' + new_name, old.read(prefix + 'screenshots/' + old_name),
            'Actual A-090 browser capture, historical; not a new render')

with zipfile.ZipFile(STUDIO) as studio:
    prefix = 'LeafLab_Presentation_Studio/'
    for item in studio.infolist():
        name = item.filename.removeprefix(prefix)
        if name.startswith('assets/') or name in ('evidence/ASSET_PINS.json', 'evidence/ADAPTER_PROVENANCE.json'):
            assert not stat.S_ISLNK(item.external_attr >> 16) and not item.flag_bits & 1
            add(name, studio.read(item), 'Supplied expert packet; original evidence/asset pins retained')
    js = studio.read(prefix + 'app/evidence-data.js').decode()
    data = strict_load(js[js.index('=')+1:].strip().removesuffix(';'))
    add('evidence/PROTOTYPE_DATA.json', (json.dumps(data, ensure_ascii=False, allow_nan=False) + '\n').encode(),
        'Lossless JSON projection of supplied app/evidence-data.js; no application logic')
    for name, local_path in (
        ('retained-flowers.json', ROOT/'apps/contact/src/walk/data/retained-flowers.txt'),
        ('fixed-class-source.json', ROOT/'apps/contact/src/walk/fixed-class-source.json'),
    ):
        b = studio.read(prefix + 'evidence/adapter-input/' + name)
        assert b == local_path.read_bytes(), name
        add('evidence/source-pins/' + name, b, 'Byte-identical to current A-092 source')

for name in ('teaching-main-1440.png', 'inspector-1280.png', 'inspector-view1-final.png'):
    local('screenshots/a092-' + name, CURRENT/'qa'/name, 'Actual current A-092 browser capture')
for name in ('teach-B-1280.png', 'challenge-loss-1280.png'):
    local('screenshots/unadopted-expert-' + name, REVIEW/name, 'Actual review of unadopted Presentation Studio')
local('evidence/PRESENTATION_STUDIO_REVIEW.md', REVIEW/'REVIEW.md', 'Main actual-browser and source review')

for p in sorted((ROOT/'apps/contact/src/light-table').iterdir()):
    if p.suffix in ('.ts', '.tsx', '.css'):
        local('source/' + p.relative_to(ROOT).as_posix(), p, 'Current working-tree reference, not a full app')
for rel in (
    'apps/contact/src/live.ts', 'apps/contact/src/navigation.ts',
    'apps/contact/src/walk/fixed-classes.ts',
    'src/leaflab/app/recognition.py', 'src/leaflab/app/worker.py',
    'src/leaflab/app/inspector.py', 'src/leaflab/app/testbench.py',
    'src/leaflab/app/saved_trials.py', 'src/leaflab/app/context_demo.py',
    'src/leaflab/studies/teaching_cases.py',
):
    local('source/' + rel, ROOT/rel, 'Current working-tree reference; dependencies/weights not included')
for rel in ('LIGHT_TABLE_DEMO.md', 'VISIBLE_TEACHING_SELECTION_QA_20261028.md',
            'RESULT_FIRST_TEACHING_QA_20261028.md', 'TEAM_DEMO.md'):
    local('evidence/engineering/' + rel, ROOT/'docs'/rel, 'Existing implementation/QA history; not human acceptance')

styles = "body{max-width:1120px;margin:40px auto;padding:0 24px;background:#f3f0e7;color:#204b3d;font:18px/1.6 system-ui}h1,h2{font-family:Georgia,serif}a{color:#684986}article{padding:20px 0;border-bottom:1px solid #cfd5c7}img{max-width:100%;height:auto}small{color:#52655a}code{font-size:15px}"
brief_names = sorted(n for n in payload if re.match(r'^\d\d_.*\.md$', n))
links = ''.join(f'<li><a href="{n}">{html.escape(n)}</a></li>' for n in brief_names)
index = f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LeafLab — image-first capability commission</title><style>{styles}</style><h1>An image. An obvious action. A useful result.</h1><p>Latest expert brief · 28 October 2026 · supersedes prior review-workflow commissions</p><p>The student presents; judges watch. The owner rejects the many buttons, steps, inspectors and review forms in the supplied videos. The expert is free to propose new tools, models, data or training. Current features are not a ceiling.</p><h2>Read these first</h2><ol><li><a href="00_EXPERT_PROMPT.md">The new brief</a></li><li><a href="08_VIDEO_REVIEW_AND_RESET.md">Why the previous walkthroughs miss the target</a></li><li><a href="06_ACCEPTANCE_AND_DELIVERABLES.md">What to deliver</a></li></ol><h2>The rejected walkthroughs</h2><p>Original user-supplied videos, not target designs:</p><video controls preload="metadata" style="max-width:100%" src="reference-videos/LeafLab_Walkthrough.mp4"></video><video controls preload="metadata" style="max-width:100%" src="reference-videos/LeafLab_Walkthrough_60s.mp4"></video><h2>Supporting material</h2><ul>{links}</ul><p><a href="GALLERY.html">Labelled interface history</a> · <a href="evidence/PROTOTYPE_DATA.json">Retained data</a> · <a href="MANIFEST.json">File manifest</a></p><p>Current source excerpts, actual captures, authentic inputs and compact study evidence are background resources. This packet contains no model weights, complete dataset, private runtime state, cache or nested ZIP.</p><small>Private educational expert review. Propose missing capability and its resources before execution. No new training or inference was performed for this packet.</small></html>'
add('START_HERE.html', index.encode(), 'Generated offline index of this commission')
cards = []
for name in sorted(n for n in payload if n.startswith('screenshots/')):
    label = ('CURRENT A-092' if '/a092-' in name else 'UNADOPTED EXPERT PROTOTYPE' if '/unadopted-' in name else 'HISTORICAL A-090 SURROUNDING TOOL')
    cards.append(f'<article><h2>{label}</h2><p>{html.escape(PurePosixPath(name).name)}</p><img src="{name}" alt="{html.escape(label)}" loading="lazy"></article>')
gallery = f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Actual interface gallery</title><style>{styles}</style><a href="START_HERE.html">Return to commission</a><h1>References, not an accepted direction</h1><p>All images below are actual browser captures. The owner still rejects the slide-like interaction. Do not mistake technical verification for product acceptance.</p>{"".join(cards)}</html>'
add('GALLERY.html', gallery.encode(), 'Generated labelled screenshot gallery')
add('PROVENANCE.json', (json.dumps(origins, indent=2, ensure_ascii=False)+'\n').encode(), 'Per-member source attribution')

assert sum(map(len, payload.values())) < 48 * 1024 * 1024
assert not DEST.exists(), 'Refuse to overwrite an existing delivery'
for name, content in payload.items():
    assert not name.endswith(('.pt', '.pth', '.safetensors', '.npy', '.npz', '.zip', '.sqlite3'))
    if name.endswith(('.md', '.py', '.ts', '.tsx', '.js', '.json', '.html', '.csv')):
        assert not re.search(rb'-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|\bsk-proj-[A-Za-z0-9_-]{20,}|\bghp_[A-Za-z0-9]{20,}', content), name
manifest = {'schema':'leaflab_image_first_commission_v1', 'date':'2026-10-28',
            'baseline':'A-092, current working tree; design unaccepted',
            'payload_files':len(payload), 'payload_bytes':sum(map(len,payload.values())),
            'files':[{'path':n,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()} for n,b in sorted(payload.items())]}
with zipfile.ZipFile(DEST, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for name, content in sorted(payload.items()):
        archive.writestr(NAME+'/'+name, content)
    archive.writestr(NAME+'/MANIFEST.json', json.dumps(manifest, indent=2)+'\n')

# Independent saved-archive readback. No expanded copy is produced.
images = strict_json = checked_links = 0
with zipfile.ZipFile(DEST) as archive:
    assert archive.testzip() is None
    assert len(archive.namelist()) == len(payload)+1 == len(set(archive.namelist()))
    saved_manifest = strict_load(archive.read(NAME+'/MANIFEST.json'))
    for row in saved_manifest['files']:
        name = row['path']
        b = archive.read(NAME+'/'+name)
        assert len(b) == row['bytes'] and hashlib.sha256(b).hexdigest() == row['sha256'], name
        if name.endswith('.json'):
            strict_load(b)
            strict_json += 1
        if name.lower().endswith(('.png','.jpg','.jpeg','.webp')):
            with Image.open(io.BytesIO(b)) as im:
                im.load()
            images += 1
        if name in ('START_HERE.html','GALLERY.html') or name in brief_names:
            text = b.decode()
            refs = re.findall(r'(?:href|src)="([^"]+)"',text) if name.endswith('.html') else re.findall(r'\]\(([^)]+)\)',text)
            for ref in refs:
                if not urlsplit(ref).scheme and not ref.startswith('#'):
                    assert unquote(ref).split('#')[0] in payload or ref == 'MANIFEST.json', (name,ref)
                    checked_links += 1
receipt = {'archive':DEST.name,'archive_bytes':DEST.stat().st_size,
           'archive_sha256':hashlib.sha256(DEST.read_bytes()).hexdigest(),
           'payload_files':len(payload),'payload_bytes':manifest['payload_bytes'],
           'unchanged_source_videos':2, 'strict_json_files':strict_json,'decoded_images':images,'checked_primary_links':checked_links,
           'crc_and_all_member_bytes_sha256':'PASS','expanded_copy_created':False,
           'new_training':False,'new_inference':False,'current_demo_modified':False}
with (DOWNLOADS/(NAME+'.verification.json')).open('x') as f:
    json.dump(receipt,f,indent=2);f.write('\n')
with (DOWNLOADS/'LeafLab_Image_First_Expert_Prompt_2026-10-28.md').open('xb') as f:
    f.write(payload['00_EXPERT_PROMPT.md'])
print(json.dumps(receipt,indent=2))
