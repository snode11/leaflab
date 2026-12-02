"""One source-backed expert handoff, directly into a ZIP; no expanded payload."""
from datetime import datetime, timezone
import hashlib
import html
import importlib.util
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
BRIEFS=ROOT/'docs/expert_final_demo/2026-10-28'
DOWNLOADS=Path('/Users/virayatta/Downloads')
NAME='LeafLab_Final_Demo_Expert_Pack_2026-10-28'
DEST=DOWNLOADS/(NAME+'.zip')
CANON=Path('/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification')
PREVIOUS=Path('/Users/virayatta/Library/Application Support/LeafLab-VisibleSelection-20261028')
REJECTED=Path('/Users/virayatta/Library/Application Support/LeafLab-FieldGuide-A093-20261028')
OLD=DOWNLOADS/'LeafLab_Whole_Demo_Expert_Pack_2026-10-28.zip'
payload={};origins={};hash_paths={}
MAX_TOTAL=80*1024**2
MAX_MEMBER=12*1024**2


def add(name,body,origin):
    assert name and not name.startswith('/') and '..' not in Path(name).parts and '\\' not in name
    assert name not in payload and len(body)<=MAX_MEMBER,name
    assert not name.lower().endswith(('.pt','.pth','.safetensors','.npz','.npy','.sqlite','.sqlite3','.zip','.pyc'))
    assert not any(part in ('.git','node_modules','__pycache__','.venv') for part in Path(name).parts)
    payload[name]=body;origins[name]=origin
    hash_paths.setdefault(hashlib.sha256(body).hexdigest(),name)
    return name


def shared(name,body,origin):
    old=hash_paths.get(hashlib.sha256(body).hexdigest())
    if old is not None and payload[old]==body:return old
    return add(name,body,origin)


def local(name,path,origin):
    assert path.is_file() and not path.is_symlink(),str(path)
    return add(name,path.read_bytes(),origin)


def data(name,value,origin):
    return add(name,(json.dumps(value,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode(),origin)


def source_tree(folder,extensions,exclude=()):
    for p in sorted(folder.rglob('*')):
        rel=p.relative_to(ROOT)
        if p.is_symlink():continue
        if p.is_file() and p.suffix in extensions and not any(x in rel.parts for x in ('__pycache__','node_modules','.git')) and not any(p.is_relative_to(e) for e in exclude):
            local('source/'+rel.as_posix(),p,'Current working-tree source; uncommitted, not a published release')


def build():
    assert not DEST.exists(),'Refuse to overwrite an existing delivery'
    for p in sorted(BRIEFS.iterdir()):
        if p.suffix in ('.md','.py'):local(p.name,p,'Main authored handoff and read-only verification tooling')
    short='''Please use this ZIP to build LeafLab’s final presenter-operated desktop demo, not another dashboard or slide-like inspector. The latest A-093 Field Guide was rejected: I gave ideas, not permission to replace the app. Preserve useful existing work and the Flowers identity; Tomato opens first and Flowers has its own controlled-teaching role. Make simple image interactions produce impressive, understandable, truthful results. Show what our research is useful for, not a random AI image effect. Current features are not a ceiling: propose new tools, models or training if genuinely needed, with resources and evaluation before execution. Suggest and build one connected playable direction, not just another report. Fit a five-minute demo inside a20–25-minute, three-member presentation at110 words/minute. Read00_EXPERT_PROMPT.md and the suggested presentation plan; you may improve or reject that suggestion. Deliver the prototype/integration, real asset bindings and a clear presenter script. No real PPTX is requested yet.'''
    add('SHORT_PROMPT.md',(short+'\n').encode(),'Main ready-to-send concise commission')

    # Reuse the already verified frozen evidence, not a new scientific replay.
    with zipfile.ZipFile(OLD) as old:
        prefix=old.namelist()[0].split('/')[0]+'/'
        rows={r['path']:r for r in json.loads(old.read(prefix+'MANIFEST.json'))['files']}
        for name,row in rows.items():
            if name.startswith(('replay/','evidence/frozen-source-data/','evidence/reports/','evidence/feature-transfer/')) or name=='evidence/PRIOR_ASSET_ATTRIBUTION_INDEX.csv':
                body=old.read(prefix+name)
                assert len(body)==row['bytes'] and hashlib.sha256(body).hexdigest()==row['sha256'],name
                add(name,body,'Byte-verified unchanged member of earlier complete research packet')
        for name in ('01-current-opening.png','02-current-tomato-reveal.png','05-current-flowers-study.png','07-current-pairing-control.png','09-review-adaptive.png','10-review-research-atlas.png'):
            local_name='screenshots/historical-a090/'+name
            body=old.read(prefix+'screenshots/'+name)
            row=rows['screenshots/'+name];assert hashlib.sha256(body).hexdigest()==row['sha256']
            add(local_name,body,'Actual historical A-090 capture; not a final target')

    # Full application source, without generated build trees, weights or vendors.
    source_tree(ROOT/'apps/contact/src',{'.ts','.tsx','.css','.json','.txt','.png','.svg','.woff2'})
    source_tree(ROOT/'apps/contact/tests',{'.ts','.tsx','.mjs'})
    source_tree(ROOT/'apps/contact/scripts',{'.mjs','.py'})
    source_tree(ROOT/'apps/contact/public',{'.woff2','.txt','.svg','.png'})
    source_tree(ROOT/'src/leaflab',{'.py','.html','.mjs','.css','.json'},exclude=(ROOT/'src/leaflab/web/contact',))
    source_tree(ROOT/'tests/leaflab',{'.py','.mjs'})
    source_tree(ROOT/'experiments',{'.py','.md','.txt','.toml','.yaml'})
    for rel in ('apps/contact/package.json','apps/contact/package-lock.json','apps/contact/tsconfig.json','apps/contact/vite.config.ts','apps/contact/index.html','apps/contact/README.md','pyproject.toml','README.md'):
        local('source/'+rel,ROOT/rel,'Current working-tree build/runtime instructions; dependencies excluded')
    for name in ('TEAM_DEMO.md','FIELD_GUIDE_QA_20261028.md','VISIBLE_TEACHING_SELECTION_QA_20261028.md','RESULT_FIRST_TEACHING_QA_20261028.md','TEACHING_CONNECTIONS_METHOD_20261028.md','LIGHT_TABLE_DEMO.md'):
        local('evidence/engineering/'+name,ROOT/'docs'/name,'Historical engineering record; technical checks are not product approval')
    for name in ('FLOWERS102_FINAL_TEST_FINDINGS.md','FLOWERS102_FINAL_TEST_METHODS.md','FLOWERS102_FINAL_TEST_CLASSES.md','FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md','PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md'):
        p=ROOT/'docs/research'/name
        if 'evidence/reports/'+name not in payload:local('evidence/reports/'+name,p,'Current exact authoritative scientific report')
    native_manifest=CANON/'outputs/final_demo/20261021/demo-assets.json'
    local('evidence/native-demo/PINNED_ASSET_MANIFEST.json',native_manifest,'Existing native asset registry; no trained weights copied')
    for name in ('native-parity.json','native-example-checks.json','browser-flowers-export.json','browser-tomato-export.json','browser-user-file-export.json','delivery-verification.json'):
        local('evidence/native-demo/'+name,REJECTED/'qa'/name,'Actual A-093 Main native/browser check, not new benchmark accuracy')

    # Preserve genuine photographs and class membership, using shared bytes.
    sys.path.insert(0,str(ROOT/'src'))
    from leaflab.app.field_guide_assets import FieldGuideAssetsService
    from leaflab.demo import assets
    svc=FieldGuideAssetsService(CANON);private=svc._admitted();catalogue=svc.read();photo_rows=[]
    api=json.loads(payload['replay/request-map.json'])
    for key,image in private['_images'].items():
        file=CANON/image['path'];assert not file.is_symlink()
        body=file.read_bytes();assert len(body)==image['bytes'] and hashlib.sha256(body).hexdigest()==image['sha256']
        member=shared('assets/photos/'+image['sha256']+'.jpg',body,'Exact canonical photograph; source SHA/membership and rights retained in catalogue')
        photo_rows.append(dict(id=key,file=member,sha256=image['sha256'],bytes=image['bytes'],source_relative_path=image['path']))
        api['/api/demo/field-guide/images/'+key]=dict(file=member,status=200,content_type='image/jpeg')
    data('assets/photo-index.json',photo_rows,'Declared exact image-to-packet mapping; deduplicated by SHA')
    member=data('assets/catalogue.json',catalogue,'Exact metadata projection from pinned local catalogue; no model/image decoding')
    api['/api/demo/field-guide/catalog']=dict(file=member,status=200,content_type='application/json')
    ready=dict(schema='leaflab_demo_readiness_v1',default_task_id='tomato',tasks=[dict(task_id=t,display_name=t.title(),model_id=assets.model_identity(t)['id'],class_count=n,ready=False,status='unavailable',reason='Portable saved review: native model weights and runtime are not included.') for t,n in (('tomato',3),('flowers',102))])
    paired=dict(schema='leaflab_flower_guide_readiness_v1',ready=False,reason='Portable review only; no model execution or fake saved replacement.',models={arm:assets.model_identity('flowers',flower_arm=arm) for arm in ('A','B')})
    for path,value in (('/api/demo/readiness',ready),('/api/demo/flower-guides/readiness',paired)):
        member=data('preview/'+('pair-readiness.json' if 'flower-guides' in path else 'readiness.json'),value,'Explicit portable capability unavailability, not a captured native result')
        api[path]=dict(file=member,status=200,content_type='application/json')

    # Keep both immutable compiled references; large identical assets use one body.
    builds={}
    for version,folder in (('previous',PREVIOUS),('rejected',REJECTED)):
        manifest=json.loads((folder/'build/static-manifest.json').read_bytes());mapping={}
        for row in manifest['assets']:
            body=(folder/'build'/row['path']).read_bytes()
            assert len(body)==row['bytes'] and hashlib.sha256(body).hexdigest()==row['sha256']
            member=shared('preview/blobs/'+row['sha256']+Path(row['path']).suffix,body,'Unmodified compiled '+version+' reference asset')
            mapping[row['path']]=dict(file=member,mime=row['mime'],sha256=row['sha256'],bytes=row['bytes'])
        builds[version]=mapping
    data('preview/MAP.json',dict(builds=builds,api=api,default='previous',scope='Exact saved review; all writes and native requests refused'),'Portable read-only routing, not production capability claims')
    for name in ('teaching-main-1440.png','inspector-1280.png','inspector-view1-final.png'):
        local('screenshots/previous-a092/'+name,PREVIOUS/'qa'/name,'Actual preceding A-092 capture; not claimed product-approved')
    for name in ('final-tomato-desktop.png','final-flowers-desktop.png','flowers-regression.png','flowers-user-file-recovered.png'):
        local('screenshots/rejected-a093/'+name,REJECTED/'qa'/name,'Actual latest A-093 capture; USER REJECTED this main experience')
    for name in ('LeafLab_Walkthrough.mp4','LeafLab_Walkthrough_60s.mp4','LeafLab_First_30_Seconds-3.mp4'):
        local('reference-videos/'+name,DOWNLOADS/name,'Unmodified user-supplied video; reference/critique, not target approval')
    with zipfile.ZipFile(DOWNLOADS/'LeafLab_Field_Guide_Package-2.zip') as expert:
        path='LeafLab_Field_Guide_Package/LeafLab_Field_Guide.html'
        add('references/corrected-expert-idea.html',expert.read(path),'Corrected user-supplied idea/prototype; not authority for replacement')
    local('references/corrected-expert-brief.md',DOWNLOADS/'LeafLab_Demo_Design_Brief-2.md','Original user-supplied corrected brief, not this commission')
    slides=ROOT/'docs/expert_slides_handoff/2026-10-28-image-concepts'
    for name in ('01_TIMING_AND_SPEAKERS.md','02_SLIDE_STORYBOARD.md','SLIDE_PLAN.json'):
        local('presentation/'+name,slides/name,'Prior proposed 30-concept presentation outline; expert may improve; no deck created')

    styles='body{max-width:1100px;margin:38px auto;padding:0 24px;background:#f6f3e9;color:#244438;font:17px/1.65 system-ui}h1,h2{font-family:Georgia,serif;font-weight:400}a{color:#715189}article{padding:20px 0;border-top:1px solid #cbd1c0}img,video{max-width:100%;height:auto}code{font-size:14px}small{color:#596a60}.notice{padding:18px;background:#e9deed;border-left:5px solid #855b9c}'
    links=''.join(f'<li><a href="{p.name}">{html.escape(p.stem)}</a></li>' for p in sorted(BRIEFS.glob('[0-9][0-9]_*.md')))
    start=f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LeafLab final expert commission</title><style>{styles}</style><h1>Finish one meaningful, image-led LeafLab demo.</h1><p class="notice">The latest Field Guide was rejected. It was an idea, not permission to replace the app. Previous work is preserved. The expert may propose a better direction; no supplied prototype is an approved final design.</p><h2>Read first</h2><ol><li><a href="00_EXPERT_PROMPT.md">The final commission</a></li><li><a href="01_SUGGESTED_DEMO_AND_PRESENTATION.md">Suggested tools and whole-presentation plan</a></li><li><a href="02_CURRENT_BUILD_AND_REJECTIONS.md">What exists and what failed</a></li></ol><p><a href="GALLERY.html">Actual labelled screenshot gallery</a> · <a href="SHORT_PROMPT.md">Short send-with-ZIP prompt</a></p><h2>Operate the references</h2><p>After extracting, run <code>python3 RUN_REVIEW.py --version previous</code> and open its printed URL. Use <code>--version rejected</code> only to inspect the latest rejected surface. Standard Python, no model downloads, no installation, no network beyond loopback, all writes refused. The new prototype must improve on these references, not reproduce their problems.</p><h2>What is included</h2><p>Complete current application/method source and tests, dependency locks, both compiled references, actual screenshots/videos, exact retained study data and class/paired records,13 example photographs and210 training references, native result receipts, the30-concept slide outline and speaker timing. No weights, full datasets, private workspace databases, credentials, Git history, environment or cache.</p><ul>{links}</ul><p>Verify with <code>python3 VERIFY_PACKAGE.py</code>. No training, inference, app change or external upload was performed for this package. Private educational expert review only. Original historical report links may refer to the owner's filesystem; the corresponding supplied reports are indexed under evidence/reports.</p><p><a href="MANIFEST.json">Member hashes</a> · <a href="PROVENANCE.json">Source and capability provenance</a></p></html>'''
    add('START_HERE.html',start.encode(),'Offline package landing, not a proposed application screen')
    gallery=[]
    for name in sorted(n for n in payload if n.startswith('screenshots/')):
        label='LATEST A-093 — USER REJECTED' if '/rejected-a093/' in name else 'PRECEDING A-092 — REFERENCE, NOT FINAL ACCEPTANCE' if '/previous-a092/' in name else 'HISTORICAL RESEARCH TOOL — CAPABILITY REFERENCE'
        gallery.append(f'<article><h2>{label}</h2><p>{html.escape(Path(name).name)}</p><img src="{name}" alt="{html.escape(label)}" loading="lazy"></article>')
    add('GALLERY.html',f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Actual reference screens, not a target</title><style>{styles}</style><a href="START_HERE.html">Return to brief</a><h1>Preserve useful work. Do not repeat the rejected direction.</h1><p>These are actual browser captures. None is a newly generated final design.</p>{"".join(gallery)}</html>'.encode(),'Labelled actual-render gallery')
    data('PROVENANCE.json',dict(date=datetime.now(timezone.utc).isoformat(),head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),source='Current mixed working tree, including uncommitted work; not a commit/push or exact pre-A093 source snapshot',app_changed_for_packet=False,new_inference=False,new_training=False,new_download=False,new_provider_action=False,bytes_reused_from=OLD.name,latest_a093='rejected_by_owner',previous_a092='reference_not_final_approval',model_weights_included=False,origins=origins.copy()),'Per-member provenance and explicit scope')
    total=sum(map(len,payload.values()));assert total<MAX_TOTAL,(total,MAX_TOTAL)
    for name,body in payload.items():
        if Path(name).suffix in ('.md','.py','.ts','.tsx','.js','.mjs','.json','.html','.csv','.toml'):
            assert not re.search(rb'-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|\bsk-proj-[A-Za-z0-9_-]{20,}|\bghp_[A-Za-z0-9]{20,}',body),name
    manifest=dict(schema='leaflab_final_demo_expert_pack_v1',payload_files=len(payload),payload_bytes=total,
        files=[dict(path=name,bytes=len(body),sha256=hashlib.sha256(body).hexdigest()) for name,body in sorted(payload.items())])
    with zipfile.ZipFile(DEST,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for name,body in sorted(payload.items()):archive.writestr(NAME+'/'+name,body)
        archive.writestr(NAME+'/MANIFEST.json',json.dumps(manifest,allow_nan=False,indent=2)+'\n')
    assert DEST.stat().st_size<64*1024**2
    spec=importlib.util.spec_from_file_location('packet_verify',BRIEFS/'VERIFY_PACKAGE.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    result=module.verify(DEST,decode_images=True)
    result.update(archive=DEST.name,archive_bytes=DEST.stat().st_size,archive_sha256=hashlib.sha256(DEST.read_bytes()).hexdigest(),photos=223,compiled_references=2,app_changed=False,new_inference=False,new_training=False,new_provider_action=False,expanded_tree_created=False)
    with (DOWNLOADS/(NAME+'.verification.json')).open('x') as stream:json.dump(result,stream,allow_nan=False,indent=2);stream.write('\n')
    with (DOWNLOADS/'LeafLab_Final_Demo_Expert_Prompt_2026-10-28.md').open('xb') as stream:stream.write(payload['SHORT_PROMPT.md'])
    print(json.dumps(result,indent=2))


if __name__=='__main__':build()
