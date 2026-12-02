"""Build one bounded model-free expert ZIP directly from verified canonical files."""
from datetime import datetime, timezone
import hashlib
import html
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
BRIEF = ROOT / 'docs/expert_demo_handoff/2026-10-30-ambitious'
sys.path.insert(0, str(BRIEF))
from RUN_REVIEW import NAME, safe_name, strict
from VERIFY_PACKAGE import FORBIDDEN, SECRETS, TEXT, verify

DOWNLOADS = Path('/Users/virayatta/Downloads')
DEST = DOWNLOADS / (NAME + '.zip')
BASE = Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-Demo-20261030')
PRESENTER = Path('/Users/virayatta/Library/Application Support/LeafLab-Presenter-TenView-20261029')
DECK = Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/output')
FEATURE = Path('/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers_feature_transfer_57958775_20261027')
PRIVATE_PARTS = {'.git', '.venv', 'node_modules', '__pycache__', '.ssh', '.codex', '.pytest_cache'}


class Payload:
    def __init__(self):
        self.rows = {}
        self.origins = {}
        self.hash_names = {}

    def add(self, name, body, origin):
        p = PurePosixPath(name)
        if not safe_name(name) or p.suffix.lower() in FORBIDDEN or any(v in PRIVATE_PARTS for v in p.parts) or p.name.startswith('.env') or name in self.rows:
            raise ValueError('Unsafe, forbidden or duplicate payload: ' + name)
        if len(body) > 12 * 1024**2 or sum(map(len, self.rows.values())) + len(body) > 100 * 1024**2:
            raise ValueError('Payload byte cap exceeded')
        if p.suffix in TEXT and re.search(SECRETS, body):
            raise ValueError('Secret-shaped payload: ' + name)
        if p.suffix == '.json':
            strict(body)
        self.rows[name] = body
        self.origins[name] = origin
        self.hash_names.setdefault(hashlib.sha256(body).hexdigest(), name)
        return name

    def shared(self, name, body, origin):
        existing = self.hash_names.get(hashlib.sha256(body).hexdigest())
        return existing if existing is not None and self.rows[existing] == body else self.add(name, body, origin)

    def file(self, name, path, origin, expected=None):
        if not path.is_file() or path.is_symlink():
            raise ValueError('Missing/nonregular source: ' + str(path))
        body = path.read_bytes()
        if expected and (len(body) != expected['bytes'] or hashlib.sha256(body).hexdigest() != expected['sha256']):
            raise ValueError('Canonical source changed: ' + name)
        if name in self.rows:
            if self.rows[name] != body:
                raise ValueError('Conflicting canonical source: ' + name)
            return name
        return self.add(name, body, origin)

    def data(self, name, value, origin):
        return self.add(name, (json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + '\n').encode(), origin)


def source_tree(payload, folder, extensions):
    for p in sorted((ROOT / folder).rglob('*')):
        if p.is_file() and not p.is_symlink() and p.suffix in extensions and not any(v in PRIVATE_PARTS for v in p.parts) and not p.is_relative_to(ROOT / 'src/leaflab/web/contact'):
            payload.file('source/' + p.relative_to(ROOT).as_posix(), p, 'Current mixed working-tree source, not a commit or published release')


def bind_routes(payload, routes, recover):
    result = {}
    for route, row in routes.items():
        member = row['file']
        if member not in payload.rows:
            digest = row.get('sha256')
            member = payload.hash_names.get(digest)
            if member is None:
                raw = recover(row)
                if len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != digest:
                    raise ValueError('Recovered route bytes differ: ' + route)
                member = payload.shared('preview/shared/' + digest + PurePosixPath(row['file']).suffix,
                                        raw, 'Exact route response recovered by recorded size/SHA, not a substituted result')
        result[route] = dict(row, file=member)
    return result


def build():
    if DEST.exists():
        raise ValueError('Refuse to overwrite an existing delivery')
    p = Payload()
    for f in sorted(BRIEF.iterdir()):
        if f.suffix in ('.md', '.py'):
            p.file(f.name, f, 'Main authored external-expert commission / read-only preview tooling')

    composition = strict((BASE / 'readable-r6/composition.json').read_bytes())
    if composition['native_commands'] is not False:
        raise ValueError('The reference must remain saved-only')
    staged = {r['path']: r for r in composition['source_files']}
    manifest_raw = (PRESENTER / 'PRESENTER_ASSETS.json').read_bytes()
    if hashlib.sha256(manifest_raw).hexdigest() != composition['presenter_manifest_sha256']:
        raise ValueError('Presenter manifest changed')
    manifest = strict(manifest_raw)
    # Exactly one copy of current presenter assets, source overrides from R6.
    for row in manifest['files']:
        if row['path'].startswith('demo/') and row['path'] not in staged:
            p.file('preview/presenter/' + row['path'][5:], PRESENTER / row['path'], 'Pinned canonical current saved asset; rights/bindings unchanged', row)
    for row in staged.values():
        p.file('preview/presenter/' + row['path'][5:], Path(composition['source_root']) / row['path'][5:], 'Exact R6 source-pinned readable reference', row)
    p.file('preview/full-index.html', ROOT / 'apps/presenter/index.html', 'Preserved original full-workbench entry; assets/source shared through /full/')

    retained = PRESENTER / 'retained'
    retained_manifest = strict((retained / 'MANIFEST.json').read_bytes())
    for row in retained_manifest['files']:
        if row['path'].startswith(('replay/', 'evidence/')):
            p.file(row['path'], retained / row['path'], 'Manifest-verified canonical frozen evidence; historical statements are not instructions', row)
    api = strict(p.rows['replay/request-map.json'])
    contact = Path(composition['contact_root'])
    contact_raw = (contact / 'static-manifest.json').read_bytes()
    if hashlib.sha256(contact_raw).hexdigest() != composition['contact_manifest_sha256']:
        raise ValueError('Compiled research manifest changed')
    for row in strict(contact_raw)['assets']:
        p.file('preview/contact/' + row['path'], contact / row['path'], 'Unmodified current compiled research interface with original font licenses', row)

    # Optional older image-catalogue routes, not old UI, reused by exact hash.
    old_path = DOWNLOADS / 'LeafLab_Final_Demo_Expert_Pack_2026-10-28.zip'
    with zipfile.ZipFile(old_path) as old:
        prefix = 'LeafLab_Final_Demo_Expert_Pack_2026-10-28/'
        old_manifest = strict(old.read(prefix + 'MANIFEST.json'))
        old_rows = {r['path']: r for r in old_manifest['files']}
        old_hashes = {r['sha256']: r['path'] for r in old_manifest['files']}
        old_api = strict(old.read(prefix + 'preview/MAP.json'))['api']
        for route, row in old_api.items():
            if route.startswith('/api/demo/field-guide/'):
                raw = old.read(prefix + row['file'])
                expected = old_rows[row['file']]
                if len(raw) != expected['bytes'] or hashlib.sha256(raw).hexdigest() != expected['sha256']:
                    raise ValueError('Earlier catalogue member changed')
                suffix = PurePosixPath(row['file']).suffix
                member = p.shared('preview/shared/' + expected['sha256'] + suffix, raw, 'Exact earlier admitted catalogue/photo, deduplicated against current assets')
                api[route] = dict(file=member, status=row['status'], content_type=row['content_type'])
        api = bind_routes(p, api, lambda row: old.read(prefix + old_hashes[row['sha256']]))

    pins = dict(
        A=dict(id='flowers_fixed:ordinary:17', checkpoint_sha256='4567916acdc75fb71ab650c79a5c12a4d83fd786c342664f59e88c40b548d41e', training_condition='ordinary', seed=17, selected_epoch=15),
        B=dict(id='flowers_fixed:view_matched:17', checkpoint_sha256='b61d25a51d2f803040626f876c0a39963330d623939f2016fb82bc7a7fde5cfd', training_condition='view_matched', seed=17, selected_epoch=20))
    reason = 'Portable retained-data reference. Trained weights and native runtime are not included.'
    ready = {'schema': 'leaflab_demo_readiness_v1', 'default_task_id': 'tomato', 'tasks': [dict(task_id=t, model_id=m, class_count=n, ready=False, status='unavailable', reason=reason) for t, m, n in [
        ('tomato', 'tomato_compact:cross_source:20260926', 3), ('flowers', pins['A']['id'], 102)]]}
    pair_ready = dict(schema='leaflab_flower_guide_readiness_v1', ready=False, reason=reason, models=pins)
    for route, data, name in [('/api/demo/readiness', ready, 'readiness'), ('/api/demo/flower-guides/readiness', pair_ready, 'pair-readiness')]:
        member = p.data('preview/' + name + '.json', data, 'Explicit current portable unavailability, not a captured native result')
        api[route] = dict(file=member, status=200, content_type='application/json')
    p.data('preview/MAP.json', dict(api=api, native_execution=False, scope='Exact retained-data reference, not the requested new concept'), 'Read-only source-bound route map')

    for folder in ('apps/contact/src', 'apps/contact/tests', 'apps/contact/scripts', 'apps/contact/public', 'src/leaflab', 'tests/leaflab', 'apps/presenter/tests'):
        source_tree(p, folder, {'.py', '.ts', '.tsx', '.mjs', '.js', '.css', '.json', '.md', '.txt', '.svg', '.woff2', '.png', '.jpg', '.jpeg', '.webp'})
    for rel in ('pyproject.toml', 'README.md', 'apps/contact/package.json', 'apps/contact/package-lock.json', 'apps/contact/tsconfig.json', 'apps/contact/vite.config.ts', 'apps/contact/index.html', 'tools/presenter/stage_presentation_workbench.py', 'tools/presenter/serve_unified_workbench.py', 'tools/presenter/stage_presenter_extension.py', 'tools/presenter/stage_presenter_live.py', 'tools/storage_guard.py'):
        if 'source/' + rel not in p.rows and (ROOT / rel).is_file():
            p.file('source/' + rel, ROOT / rel, 'Current source/setup/dependency lock; no vendor/model/cache payload')
    for folder in ('experiments/flowers_feature_transfer', 'experiments/teaching_bridge'):
        source_tree(p, folder, {'.py', '.md', '.toml', '.yaml'})
    for name in ('FLOWERS102_FINAL_TEST_FINDINGS.md', 'FLOWERS102_FINAL_TEST_METHODS.md', 'FLOWERS102_FINAL_TEST_CLASSES.md', 'FLOWERS102_RESEARCH_REVIEW.md', 'FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md', 'PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md'):
        dest = 'evidence/reports/' + name
        body = (ROOT / 'docs/research' / name).read_bytes()
        if dest in p.rows:
            if p.rows[dest] != body:
                raise ValueError('Current report conflicts with retained report')
        else:
            p.add(dest, body, 'Current controlling scientific report; original citations/limits retained')
    for name in ('analysis.json', 'feature-transfer-report.md'):
        p.file('evidence/feature-transfer/' + name, FEATURE / name, 'Verified terminal readable projection; no checkpoint/archive copy or re-analysis')
    for name in ('READABLE_COHERENT_DEMO_QA_20261030.md', 'PRESENTATION_DEMO_RUN_20261030.md', 'UNIFIED_WORKBENCH_TEAM.md', 'AMBITIOUS_DEMO_EXPERT_BRIEF_REVIEW_20261030.md'):
        p.file('evidence/engineering/' + name, ROOT / 'docs' / name, 'Current engineering/handoff scope; internal AI checks are not human concept approval')

    deck_name = 'LeafLab_Complete_Editable_50_Slides_2026-10-30.pptx'
    p.file('presentation/LeafLab_50_Slides.pptx', DECK / deck_name, 'Unchanged current editable50-slide expert-template presentation')
    if hashlib.sha256(p.rows['presentation/LeafLab_50_Slides.pptx']).hexdigest() != '05906ea30fb53f3ad1490df7d49271c739bef26e75d9ed017b73f059a34ae479':
        raise ValueError('Final presentation bytes changed')
    p.file('presentation/SCRIPTS_AND_RUN_SHEET.md', DECK / 'LeafLab_50_Slides_Scripts_and_Run_Sheet_2026-10-30.md', 'Unchanged current complete notes and23-minute timing plan')
    p.file('presentation/CURRENT_STORYLINE.md', ROOT / 'docs/presentation/LEAFLAB_FINAL_STORYLINE_20261030.md', 'Current50-slide story; historical40-slide discussion clearly labelled')
    p.file('presentation/EDITABILITY_AND_QA.md', ROOT / 'docs/TEMPLATE_FIFTY_PRESENTATION_QA_20261030.md', 'Existing presentation verification, not rerun for this packet')

    gallery = []
    shots = [('readable-r6-tomato-1440.png', 'Current readable reference: concept still criticized as slide-like'),
             ('readable-r3-flowers-1440.png', 'Current refinement: selected Flowers correction'),
             ('readable-r3-overview-1440.png', 'Actual captured whole-view inputs and outputs'),
             ('readable-r3-detail-1440.png', 'Actual pooled detail output, not individual tile scores'),
             ('readable-r3-fused-1440.png', 'Actual fixed equal fusion'),
             ('readable-r3-regression-1280.png', 'Selected regression remains visible'),
             ('readable-r5-explore-class-map-1440.png', 'Full retained research class-map reference'),
             ('readable-r5-adaptive-1440.png', 'Separate completed adaptive study, not promoted'),
             ('readable-r5-method-1440.png', 'Current explanatory sheet: context, not a proposed main interaction'),
             ('readable-r5-study-scrolled-1440.png', 'Full-study gains and harms, not chosen-photo performance')]
    for file, label in shots:
        member = p.file('screenshots/' + file, BASE / file, 'Actual rendered browser image during current refinement, not generated concept art')
        gallery.append(f'<figure><figcaption>{html.escape(label)} · {html.escape(file)}</figcaption><img loading="lazy" src="{member}" alt="{html.escape(label)}"></figure>')

    css = 'body{max-width:1140px;margin:40px auto;padding:0 28px;background:#f3f1e8;color:#214a3c;font:18px/1.6 system-ui}h1,h2{font-family:Georgia,serif;font-weight:400}h1{font-size:46px;line-height:1.1}a{color:#72518b}li{margin:10px 0}img{max-width:100%;height:auto}.notice{padding:20px;background:#e9e0f0;border-left:5px solid #76548c}figure{margin:36px 0}code{font-size:16px}nav{display:flex;flex-wrap:wrap;gap:20px}'
    links = ''.join(f'<li><a href="{n}">{html.escape(n[:-3].replace("_", " "))}</a></li>' for n in sorted(p.rows) if re.fullmatch(r'0\d_[^/]+\.md', n))
    start = f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LeafLab ambitious demo commission</title><style>{css}</style><h1>A substantial research demo.<br>Not another clickable presentation.</h1><p class="notice"><strong>Main target:10–12 minutes of meaningful image-operated capability.</strong> Also supply a separate five-minute cut. The demo must not be finished after one button click. Existing features and the assistant's preferred story are not a ceiling.</p><nav><a href="00_SEND_TO_EXPERT.md">Short commission</a><a href="01_COMMISSION.md">Full brief</a><a href="GALLERY.html">Actual current screens</a><a href="presentation/LeafLab_50_Slides.pptx">Editable50-slide presentation</a></nav><h2>Start here</h2><ol>{links}</ol><h2>Operate the reference, then improve the concept</h2><p>Run <code>python3 RUN_REVIEW.py</code> and open its printed address. No installation, weights or GPU. Native actions are refused; real retained outputs are labelled saved. The current structure is being challenged, not supplied as the approved target.</p><nav><a href="presenter/">Current readable saved route</a><a href="full/">All retained workbench tools</a><a href="contact/">Research interface</a></nav><p>Those three app links require the local review server. Brief/gallery links also open directly from the extracted folder.</p><h2>Complete context</h2><ul><li><a href="presentation/SCRIPTS_AND_RUN_SHEET.md">All50 scripts and current timing</a></li><li><a href="presentation/CURRENT_STORYLINE.md">Current presentation storyline</a></li><li><a href="evidence/reports/FLOWERS102_FINAL_TEST_FINDINGS.md">Primary Flowers findings</a></li><li><a href="evidence/reports/FLOWERS102_FINAL_TEST_METHODS.md">Method and evaluation</a></li><li><a href="preview/presenter/data/ASSET_BINDINGS.md">Authentic asset bindings and limitations</a></li><li><a href="PROVENANCE.json">Authorship, provenance and unchanged boundaries</a></li><li><a href="MANIFEST.json">Every member's size/SHA</a></li></ul><p>Verify with <code>python3 VERIFY_PACKAGE.py</code>. No model/data cache, credential, private workspace or Git history is bundled. Private educational review; original rights remain. This packaging task did not modify the app or PPT, execute inference/train, spend, upload or publish.</p></html>'''
    start = start.replace('<h2>Start here</h2>', '<p class="notice"><a href="08_CREATIVE_FREEDOM.md"><strong>Latest user direction: invent within the topic.</strong></a> The current app, models, datasets and slide order are background, not a required blueprint. New concepts, tools and training proposals are welcome.</p><h2>Start here</h2>')
    p.add('START_HERE.html', start.encode(), 'Main package landing; not a new app concept')
    p.add('GALLERY.html', (f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Actual current LeafLab reference</title><style>{css}</style><a href="START_HERE.html">Return to commission</a><h1>Actual current reference</h1><p>Functionally checked retained-data UI, but not accepted as a substantial final demo. These are real browser captures. Do not reproduce the slideshow-like structure merely because it is supplied.</p>' + ''.join(gallery)).encode(), 'Labelled actual-render gallery')
    origins = p.origins.copy()
    p.data('PROVENANCE.json', dict(created_utc=datetime.now(timezone.utc).isoformat(),
        client_date='2026-10-30', client_timezone='Asia/Shanghai',
        source_scope='Current mixed working tree including uncommitted work, exact stagedR6 source and canonical admitted assets; not a commit/push',
        head=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        current_concept_accepted=False, full_demo_target_minutes=[10,12], short_presentation_cut_minutes=5,
        models_included=False, app_changed=False, ppt_changed=False, new_inference=False,
        new_training=False, new_download=False, provider_action=False, external_upload=False,
        original_r6_composition_sha256=hashlib.sha256((BASE/'readable-r6/composition.json').read_bytes()).hexdigest(),
        origins=origins), 'Per-member source lineage, not human or scientific approval')

    # Verify newly authored primary landing/gallery links, not old report filesystem links.
    checked = 0
    for landing in ('START_HERE.html', 'GALLERY.html'):
        for target in re.findall(r'(?:href|src)="([^"#]+)"', p.rows[landing].decode()):
            if target in ('presenter/', 'full/', 'contact/'):
                continue
            if target not in p.rows and target != 'MANIFEST.json':
                raise ValueError('Unresolved primary link: ' + target)
            checked += 1
    manifest = dict(schema='leaflab_ambitious_demo_expert_pack_v1', payload_files=len(p.rows),
                    payload_bytes=sum(map(len,p.rows.values())),
                    files=[dict(path=n, bytes=len(b), sha256=hashlib.sha256(b).hexdigest()) for n,b in sorted(p.rows.items())])
    with zipfile.ZipFile(DEST, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for n,b in sorted(p.rows.items()):
            z.writestr(NAME+'/'+n,b)
        z.writestr(NAME+'/MANIFEST.json', json.dumps(manifest,allow_nan=False,indent=2)+'\n')
    result = verify(DEST, decode_images=True)
    result.update(archive=DEST.name, archive_bytes=DEST.stat().st_size,
                  archive_sha256=hashlib.sha256(DEST.read_bytes()).hexdigest(),
                  primary_links_checked=checked, expanded_tree_created=False,
                  full_demo_target_minutes=[10,12], short_cut_minutes=5)
    if DEST.stat().st_size > 100*1024**2:
        raise ValueError('Archive exceeds admitted output budget')
    with (DOWNLOADS / (NAME+'.verification.json')).open('x') as f:
        json.dump(result,f,allow_nan=False,indent=2)
        f.write('\n')
    with (DOWNLOADS / 'LeafLab_Send_to_Expert_2026-10-30.md').open('xb') as f:
        f.write(p.rows['00_SEND_TO_EXPERT.md'])
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    build()
