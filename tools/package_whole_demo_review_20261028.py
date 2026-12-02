"""Build a bounded private expert-review staging tree from explicit local sources."""
import hashlib
import html
import http.cookiejar
import json
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl, urlencode

REPO = Path(__file__).resolve().parents[1]
BRIEFS = REPO/'docs/expert_demo_handoff/2026-10-28-whole-demo'
ROOT = Path('/Users/virayatta/Library/Application Support/LeafLab-WholeDemoReview-20261028')
PREVIEW = Path('/Users/virayatta/Library/Application Support/LeafLab-TeachingConnections-20261028')
BASE = 'http://127.0.0.1:51776'
LIMIT = 100 * 1024 * 1024


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+'\n')


def copy(src, dest):
    if src.is_symlink():
        raise ValueError(f'Symlink not admitted: {src}')
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)


def copy_tree(src, dest):
    for file in sorted(src.rglob('*')):
        if file.is_file() and not any(x in ('__pycache__', 'node_modules', '.DS_Store') for x in file.parts):
            copy(file, dest/file.relative_to(src))


def key(url):
    p = urlsplit(url)
    return p.path + ('?'+urlencode(sorted(parse_qsl(p.query))) if p.query else '')


def image_urls(data):
    if isinstance(data, dict):
        for value in data.values():
            yield from image_urls(value)
    elif isinstance(data, list):
        for value in data:
            yield from image_urls(value)
    elif isinstance(data, str) and data.startswith('/api/'):
        path = urlsplit(data).path
        if path.endswith(('.jpg', '.jpeg', '.png', '.webp', '/image')):
            yield data


def main():
    ROOT.mkdir(exist_ok=False)
    for file in BRIEFS.iterdir():
        if file.is_file(): copy(file, ROOT/file.name)
    copy_tree(PREVIEW/'build', ROOT/'build')
    for name in ('src', 'tests', 'public'):
        copy_tree(REPO/'apps/contact'/name, ROOT/'source/apps/contact'/name)
    for name in ('package.json', 'package-lock.json', 'tsconfig.json', 'vite.config.ts', 'index.html', 'README.md'):
        p = REPO/'apps/contact'/name
        if p.exists(): copy(p, ROOT/'source/apps/contact'/name)
    for folder in ('app', 'studies'):
        # Source only: no workspace databases, runtime caches or environment.
        for p in (REPO/'src/leaflab'/folder).glob('*.py'):
            copy(p, ROOT/'source/src/leaflab'/folder/p.name)
    scientific = sorted(set(p for glob in ('*FINDINGS*.md', '*METHODS*.md', '*CLASSES*.md', '*RESULTS*.md', '*RESEARCH_REVIEW*.md', '*FINAL_HANDOFF*.md')
                            for p in (REPO/'docs/research').glob(glob)))
    for p in scientific: copy(p, ROOT/'evidence/reports'/p.name)
    for name in ('LIGHT_TABLE_DEMO.md', 'TEACHING_CONNECTIONS_METHOD_20261028.md',
                 'TEACHING_CONNECTIONS_QA_20261028.md', 'TEACHING_CONNECTIONS_PRESENTATION_REVIEW_20261028.md',
                 'CLEAR_RESULTS_QA_20261028.md', 'TEACHING_TRIAL_QA_20261028.md', 'TEAM_DEMO.md'):
        copy(REPO/'docs'/name, ROOT/'evidence/engineering'/name)
    custody = Path('/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers_feature_transfer_57958775_20261027')
    for name in ('analysis.json', 'feature-transfer-report.md', 'terminal-artifact-audit.json'):
        copy(custody/name, ROOT/'evidence/feature-transfer'/name)
    for p in (PREVIEW/'qa').glob('*.json'):
        copy(p, ROOT/'verification/current-build'/p.name)
    for p in (PREVIEW/'qa').glob('final-*.png'):
        copy(p, ROOT/'screenshots'/p.name)
    for p in (REPO/'apps/contact').rglob('*LICENSE*'):
        if p.is_file() and 'node_modules' not in p.parts:
            copy(p, ROOT/'source/apps/contact'/p.relative_to(REPO/'apps/contact'))

    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    opener.open(BASE+'/contact/', timeout=15).read()
    mapping, images, failures = {}, set(), []

    def capture(url, teaching_name=None):
        try:
            response = opener.open(BASE+url, timeout=30)
        except urllib.error.HTTPError as error:
            response = error
        status = response.code
        ctype = response.headers.get('Content-Type', 'application/octet-stream')
        body = response.read(12*1024*1024+1)
        if len(body) > 12*1024*1024: raise ValueError('Oversize response')
        digest = hashlib.sha256(body).hexdigest()
        ext = '.json' if 'json' in ctype else '.csv' if 'csv' in ctype else '.png' if 'png' in ctype else '.jpg' if 'jpeg' in ctype else '.bin'
        relative = f'replay/responses/{digest}{ext}'
        target = ROOT/relative; target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists(): target.write_bytes(body)
        mapping[key(url)] = dict(file=relative, status=status, content_type=ctype, bytes=len(body), sha256=digest)
        if status != 200: failures.append(dict(route=url, status=status))
        if 'json' in ctype and status == 200:
            data = json.loads(body)
            images.update(image_urls(data))
            if teaching_name:
                copy(target, ROOT/'replay/teaching'/teaching_name)
        print(f'captured {url} status={status} bytes={len(body)}', flush=True)

    for url in ('/api/completed-studies', '/api/research-catalog', '/api/contact-details', '/api/tomato-review',
                '/api/tomato-review/saved-trials', '/api/context-trial', '/api/demo/cases'):
        capture(url)
    for fmt in ('json', 'csv'):
        for study in ('all', 'tomato_case', 'flowers_fixed', 'flowers_adaptive'):
            capture(f'/api/completed-studies/export?study={study}&format={fmt}')
        for route in ('research-catalog', 'tomato-review', 'context-trial'):
            capture(f'/api/{route}/export?format={fmt}')
    for contrast in ('b-a', 'c-a', 'c-b', 'c-d'):
        for outcome in ('correction', 'regression'):
            capture(f'/api/teaching-cases/export?contrast={contrast}&outcome={outcome}&seed=all', f'{contrast}-{outcome}.json')
    for url in sorted(images): capture(url)
    write_json(ROOT/'replay/request-map.json', mapping)
    write_json(ROOT/'CURRENT_BASELINE.json', dict(build='A-090', captured_at_utc=subprocess.check_output(['date', '-u', '+%Y-%m-%dT%H:%M:%SZ'], text=True).strip(),
        source_head=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip(),
        branch=subprocess.check_output(['git', 'branch', '--show-current'], cwd=REPO, text=True).strip(),
        source_snapshot='Current working tree, including uncommitted edits; not a publication claim',
        static_manifest_sha256=hashlib.sha256((ROOT/'build/static-manifest.json').read_bytes()).hexdigest(),
        mutations=False, model_loading=False, captured_api_count=len(mapping), unavailable=failures))
    total = sum(p.stat().st_size for p in ROOT.rglob('*') if p.is_file())
    if total > LIMIT: raise ValueError(f'Payload exceeds bounded budget: {total}')
    print(f'Staging ready: {ROOT}\nPayload bytes before screenshots/index: {total}', flush=True)


if __name__ == '__main__':
    main()
