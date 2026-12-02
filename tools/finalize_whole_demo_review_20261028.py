"""Verify and archive this one explicitly bounded expert packet; no source edits."""
import hashlib
import html
import io
import json
import re
import shutil
import zipfile
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
ROOT = Path('/Users/virayatta/Library/Application Support/LeafLab-WholeDemoReview-20261028')
BRIEFS = REPO/'docs/expert_demo_handoff/2026-10-28-whole-demo'
ZIP = Path('/Users/virayatta/Downloads/LeafLab_Whole_Demo_Expert_Pack_2026-10-28.zip')
PREFIX = 'LeafLab_Whole_Demo_Expert_Pack_2026-10-28'


def strict_json(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            if k in out: raise ValueError('Duplicate JSON key')
            out[k] = v
        return out
    def nonfinite(value):
        raise ValueError('Non-finite JSON '+value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)


class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.links = []

    def handle_starttag(self, tag, attrs):
        self.links.extend(v for k, v in attrs if k in ('href', 'src') and v)


def files():
    return sorted(p for p in ROOT.rglob('*') if p.is_file() and '__pycache__' not in p.parts
                  and p.name not in ('.DS_Store', 'MANIFEST.json'))


def main():
    if ZIP.exists(): raise ValueError('Existing output: inspect it; do not overwrite')
    for p in BRIEFS.iterdir():
        if p.is_file(): shutil.copyfile(p, ROOT/p.name)
    captions = {
        '01-current-opening': 'Current Tomato opening: selected illustrative case, prior to reveal.',
        '02-current-tomato-reveal': 'Saved Tomato reveal: a changed label is not necessarily a correction.',
        '03-current-teaching-A': 'Current A-090 teaching A: one capture, global guidance, no individual-view targets.',
        '04-current-teaching-B': 'Current A-090 teaching B: ten symbolic targets. The missing measured payoff is the owner’s criticism.',
        '05-current-flowers-study': 'Actual whole-study numbers: the strong result lives on a separate Compare page.',
        '06-current-flowers-loss-detail': 'All-class map and selected losing class; gains and harms retained.',
        '07-current-pairing-control': 'C−D remains unresolved. Both endpoints and the interval stay visible.',
        '08-review-notebook': 'Portable copy: a source-bound observation in the notebook.',
        '09-review-adaptive': 'Portable copy: adaptive comparison and completed negative study.',
        '10-review-research-atlas': 'Portable copy: all 38 catalog stages, not 38 independent successes.',
        '11-review-public-check': 'Portable copy: all ten public-photo diagnostic outcomes and Late blight failures.',
        '12-review-background-check': 'Portable copy: complete 12-photo sensitivity check, no recorded label flips.',
    }
    cards=[]
    for p in sorted((ROOT/'screenshots').glob('*.png')):
        caption=captions.get(p.stem, 'Earlier final A-090 layout verification: '+p.stem+'. This is the same baseline, not a redesign.')
        cards.append(f'<figure><a href="screenshots/{p.name}"><img loading="lazy" src="screenshots/{p.name}" alt="{html.escape(caption, quote=True)}"></a><figcaption><b>{html.escape(p.stem)}</b><br>{html.escape(caption)}</figcaption></figure>')
    (ROOT/'GALLERY.html').write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Current LeafLab screenshots</title><style>body{margin:32px;background:#f4f1e8;color:#214b40;font:17px/1.5 system-ui}a{color:#715289}h1{font:46px Georgia}figure{margin:32px 0;padding:20px;background:#fffdf6;border:1px solid #ccd3c6}img{width:100%;height:auto}figcaption{padding-top:12px}main{max-width:1500px;margin:auto}</style><main><a href="START_HERE.html">← Review index</a><h1>The actual current demo</h1><p>Current A-090 and its identical portable saved-data copy. These are screenshots of existing code, not concepts or a promised improvement. Click to inspect at full size.</p>'+''.join(cards)+'</main></html>')
    checked_links=0
    for p in (ROOT/'START_HERE.html', ROOT/'GALLERY.html'):
        parser=Links();parser.feed(p.read_text())
        for link in parser.links:
            if '://' in link or link.startswith('#'): continue
            if link == 'MANIFEST.json': continue
            target=(p.parent/link.split('#')[0]).resolve()
            if not target.is_relative_to(ROOT.resolve()) or not target.is_file(): raise ValueError(f'Broken local index link: {link}')
            checked_links+=1
    images=json_files=jsonl_rows=0
    forbidden=re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|ghp_[A-Za-z0-9]{35,}|github_pat_[A-Za-z0-9_]{50,}|sk-(?:proj-)?[A-Za-z0-9_-]{40,}')
    excluded={'.safetensors','.pt','.pth','.ckpt','.pkl','.sqlite','.sqlite3','.tar','.gz','.zip'}
    for p in files():
        if p.suffix.lower() in excluded or p.name in ('.env','.gitconfig') or p.is_symlink(): raise ValueError('Excluded file: '+str(p.relative_to(ROOT)))
        body=p.read_bytes()
        if forbidden.search(body): raise ValueError('Credential-pattern match in '+str(p.relative_to(ROOT)))
        if p.suffix.lower()=='.json': strict_json(body);json_files+=1
        elif p.suffix.lower()=='.jsonl':
            for line in body.splitlines():
                if line.strip():strict_json(line);jsonl_rows+=1
        elif p.suffix.lower() in ('.png','.jpg','.jpeg','.webp'):
            with Image.open(io.BytesIO(body)) as image: image.load()
            images+=1
    report=dict(timestamp_utc=datetime.now(timezone.utc).isoformat(), scope='Private A-090 review packet; no new scientific evaluation',
                strict_json_files=json_files, strict_jsonl_rows=jsonl_rows, decoded_images=images,
                checked_index_gallery_links=checked_links, high_confidence_credential_pattern_scan='no matches; bounded scan, not universal guarantee',
                excluded_large_runtime_files='none present', current_application_unchanged=True,
                full_zip_readback='See adjacent ZIP verification receipt, created after archive completion')
    (ROOT/'PACKAGE_VERIFICATION.json').write_text(json.dumps(report,indent=2)+'\n')
    rows=[]
    for p in files():
        body=p.read_bytes(); rows.append(dict(path=p.relative_to(ROOT).as_posix(),bytes=len(body),sha256=hashlib.sha256(body).hexdigest()))
    manifest=dict(schema='leaflab_private_review_manifest_v1',files=rows)
    (ROOT/'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
    if sum(r['bytes'] for r in rows)>100*1024*1024:raise ValueError('Size budget exceeded')
    with zipfile.ZipFile(ZIP,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in files()+[ROOT/'MANIFEST.json']:
            z.write(p,PREFIX+'/'+p.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(ZIP) as z:
        if z.testzip() is not None:raise ValueError('ZIP CRC error')
        expected={PREFIX+'/'+r['path'] for r in rows}|{PREFIX+'/MANIFEST.json'}
        if set(z.namelist())!=expected:raise ValueError('ZIP member set differs')
        for r in rows:
            body=z.read(PREFIX+'/'+r['path'])
            if len(body)!=r['bytes'] or hashlib.sha256(body).hexdigest()!=r['sha256']:raise ValueError('ZIP readback mismatch')
        if strict_json(z.read(PREFIX+'/MANIFEST.json'))!=manifest:raise ValueError('Manifest readback mismatch')
    receipt=dict(verified=True,archive=str(ZIP),archive_bytes=ZIP.stat().st_size,archive_sha256=hashlib.file_digest(ZIP.open('rb'),'sha256').hexdigest(),
                 payload_files=len(rows),archive_members=len(rows)+1,payload_bytes=sum(r['bytes'] for r in rows),**report)
    # Generated receipts only. No replacement of app or existing expert archives.
    ZIP.with_suffix('.verification.json').write_text(json.dumps(receipt,indent=2)+'\n')
    shutil.copyfile(ROOT/'00_EXPERT_PROMPT.md',ZIP.parent/'LeafLab_Expert_Request_2026-10-28.md')
    print(json.dumps(receipt,indent=2))


if __name__=='__main__':main()
