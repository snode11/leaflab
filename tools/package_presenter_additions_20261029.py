"""Build one compact accepted-demo expert commission, without model copies."""
from datetime import datetime, timezone
import hashlib
import html
import io
import json
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile

from leaflab_slide_source_20261029 import recover, outline

ROOT=Path(__file__).resolve().parents[1]
BUNDLE=Path('/Users/virayatta/Library/Application Support/LeafLab-Presenter-Live-20261029-final')
QA=Path('/Users/virayatta/Library/Application Support/LeafLab-Presenter-Live-20261029/qa')
BRIEF=ROOT/'docs/expert_additions/2026-10-29'
DOWNLOADS=Path('/Users/virayatta/Downloads')
NAME='LeafLab_Keep_And_Extend_Expert_Pack_2026-10-29'
ZIP=DOWNLOADS/(NAME+'.zip')
SOURCE=DOWNLOADS/'LeafLab_40_Page_Image_Concepts_2026-10-28.zip'
MAX=80*1024**2
BAD_SUFFIX={'.pt','.pth','.safetensors','.pkl','.pickle','.npy','.npz','.sqlite','.sqlite3','.zip','.pyc'}


def strict(raw):
    def pairs(rows):
        d={}
        for k,v in rows:
            if k in d: raise ValueError('Duplicate JSON key')
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def verify(path):
    from PIL import Image
    with zipfile.ZipFile(path) as z:
        names=z.namelist();assert len(names)==len(set(names)) and z.testzip() is None
        prefix=NAME+'/'
        manifest=strict(z.read(prefix+'MANIFEST.json'));images=jsons=total=0
        assert set(names)=={prefix+r['path'] for r in manifest['files']}|{prefix+'MANIFEST.json'}
        for row in manifest['files']:
            name=row['path'];p=PurePosixPath(name);info=z.getinfo(prefix+name)
            assert not p.is_absolute() and '..' not in p.parts and '\\' not in name
            assert p.suffix.lower() not in BAD_SUFFIX and not stat.S_ISLNK(info.external_attr>>16) and not info.flag_bits&1
            body=z.read(prefix+name);total+=len(body)
            assert len(body)==row['bytes'] and hashlib.sha256(body).hexdigest()==row['sha256'],name
            if p.suffix=='.json': strict(body);jsons+=1
            if p.suffix.lower() in ('.png','.jpg','.jpeg','.webp'):
                with Image.open(io.BytesIO(body)) as image: image.load()
                images+=1
        assert total==manifest['payload_bytes'] and len(manifest['files'])==manifest['payload_files']
        return dict(passed=True,payload_files=len(manifest['files']),payload_bytes=total,
            strict_json_files=jsons,decoded_images=images,archive_bytes=path.stat().st_size,
            archive_sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def build():
    assert not ZIP.exists(),'Refuse to overwrite an existing delivery'
    payload={};origins={}
    def add(name,body,origin):
        p=PurePosixPath(name)
        assert not p.is_absolute() and '..' not in p.parts and '\\' not in name and name not in payload
        assert p.suffix.lower() not in BAD_SUFFIX and not any(x in p.parts for x in ('.git','node_modules','.venv','__pycache__','workspace'))
        assert len(body)<12*1024**2
        if p.suffix.lower() in ('.json','.js','.mjs','.py','.html','.md','.css','.toml'):
            assert not re.search(rb'-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|\bsk-proj-[A-Za-z0-9_-]{20,}|\bghp_[A-Za-z0-9]{20,}',body),name
        if p.suffix=='.json': strict(body)
        payload[name]=body;origins[name]=origin
    def local(name,path,origin):
        assert path.is_file() and not path.is_symlink(),str(path)
        add(name,path.read_bytes(),origin)
    def data(name,value,origin): add(name,(json.dumps(value,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode(),origin)
    for p in sorted(BRIEF.iterdir()):
        if p.suffix in ('.md','.py'):local(p.name,p,'Current additive expert commission')
    for file,base,prefix in ((BUNDLE/'PRESENTER_ASSETS.json',BUNDLE,''),(BUNDLE/'retained/MANIFEST.json',BUNDLE/'retained','retained/')):
        m=strict(file.read_bytes())
        for row in m['files']:
            p=base/row['path'];body=p.read_bytes()
            assert not p.is_symlink() and len(body)==row['bytes'] and hashlib.sha256(body).hexdigest()==row['sha256']
            add(prefix+row['path'],body,'Verified current accepted presenter/source subset')
    for folder in ('apps/presenter','src/leaflab/app','src/leaflab/demo'):
        for p in sorted((ROOT/folder).rglob('*')):
            if p.is_file() and not p.is_symlink() and p.suffix in ('.py','.js','.mjs','.html','.css','.md') and '__pycache__' not in p.parts:
                local('source/'+p.relative_to(ROOT).as_posix(),p,'Current working-tree implementation/context; no publication claim')
    for rel in ('tools/stage_presenter_live.py','tests/leaflab/test_presenter_assets.py','tests/leaflab/test_presenter_bundle.py','pyproject.toml'):
        local('source/'+rel,ROOT/rel,'Current local implementation/tests')
    for name in ('PRESENTER_SCRIPT.md','PRESENTATION_RUN_OF_SHOW.md','INTEGRATION.md'):
        local('presentation/'+name,ROOT/'docs/presenter-live'/name,'Current operated demo guide and presentation slot')
    local('evidence/CURRENT_QA.md',ROOT/'docs/PRESENTER_LIVE_QA_20261029.md','Actual current verification and limitations')
    receipts=('tomato-original.json','tomato-free-crop.json','tomato-adjusted-crop.json','flowers-74.json','flowers-4-recovered.json','flowers-own-file-final.json','flowers-regression-export.json','flowers-own-file-export.json','final-native-verification.json','final-served-assets.json','layout-green-1280.json','layout-green-1440.json')
    for name in receipts:local('actual-results/'+name,QA/name,'Actual CPU/browser receipt; no benchmark claim')
    pictures=('clean-handoff-default.png','free-crop-result-1440.png','flowers-final-1280x800.png','flowers-retained-1440x1000.png')
    gallery=[]
    for name in pictures:
        local('screenshots/'+name,QA/name,'Actual browser capture, not image-generated')
        label='Actual1294×853 screenshot (legacy filename says1440)' if name=='free-crop-result-1440.png' else 'Actual rendered browser state'
        gallery.append(f'<figure><figcaption>{html.escape(name)}. {label}.</figcaption><img src="screenshots/{name}" alt="{html.escape(label)}" loading="lazy"></figure>')
    members=recover(SOURCE,lambda n:n.startswith('slide-specs/') and n.endswith('.md') or n=='DATA_BINDINGS.json')
    plan=outline(members)
    data('presentation/SLIDE_PLAN.json',plan,'Source40-page per-slide specifications; each recovered member passed length/CRC')
    data('presentation/RESEARCH_BINDINGS.json',strict(members['DATA_BINDINGS.json']),'Exact valid recovered source bindings; source ZIP itself is incomplete')
    css='body{max-width:1080px;margin:36px auto;padding:0 24px;background:#f3f1e8;color:#244438;font:17px/1.65 system-ui}h1,h2{font-family:Georgia,serif;font-weight:400}a{color:#6d5188}img{max-width:100%;height:auto}figure{margin:28px 0}code{font-size:15px}'
    start=f'''<!doctype html><html lang="en"><meta charset="utf-8"><title>Keep LeafLab. Add a useful image tool.</title><style>{css}</style><h1>Keep LeafLab. Add a useful image tool.</h1><p>The owner likes this workbench. Propose additions, not another replacement. Tomato opens first; Flowers keeps its separate controlled teaching role.</p><ol><li><a href="00_EXPERT_PROMPT.md">Read the commission</a></li><li><a href="GALLERY.html">See actual current screenshots</a></li><li><a href="01_BUILD_AND_EVIDENCE.md">Open the retained prototype and source</a></li><li><a href="SHORT_PROMPT.md">Short prompt to send with this ZIP</a></li></ol><p>Run <code>python3 RUN_REVIEW.py</code>, open the printed /demo/ address and choose Saved replay. The portable package does not contain native models. Six actual CPU receipts and the current source show what runs in the owner's local app.</p><p>New tools or training may be proposed with resources and evaluation. No training is being requested by this packet. Private expert review only. Original photograph rights remain unchanged.</p><p><a href="presentation/PRESENTER_SCRIPT.md">Operated presenter script</a> · <a href="presentation/SLIDE_PLAN.json">40-page presentation outline</a> · <a href="evidence/CURRENT_QA.md">Current capabilities and limits</a> · <a href="MANIFEST.json">All member hashes</a></p></html>'''
    add('START_HERE.html',start.encode(),'Package landing, not a new app design')
    add('GALLERY.html',(f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Actual accepted demo</title><style>{css}</style><a href="START_HERE.html">Return to brief</a><h1>Actual accepted workbench</h1><p>These are real browser captures, not generated concepts. The changed crop and native model outputs were actually executed.</p>'+''.join(gallery)).encode(),'Actual current screenshot gallery')
    data('PROVENANCE.json',dict(created_utc=datetime.now(timezone.utc).isoformat(),current_demo_preserved=True,new_inference=False,new_training=False,new_download=False,new_provider_action=False,models_included=False,source_archive_complete=False,source_scope='All40 specifications and data bindings passed local length/CRC; original ZIP is incomplete.',origins=origins.copy()),'Current source/operation boundary')
    total=sum(map(len,payload.values()));assert total<MAX
    manifest=dict(schema='leaflab_keep_and_extend_expert_pack_v1',payload_files=len(payload),payload_bytes=total,files=[dict(path=n,bytes=len(b),sha256=hashlib.sha256(b).hexdigest()) for n,b in sorted(payload.items())])
    with zipfile.ZipFile(ZIP,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,body in sorted(payload.items()):z.writestr(NAME+'/'+name,body)
        z.writestr(NAME+'/MANIFEST.json',json.dumps(manifest,allow_nan=False,indent=2)+'\n')
    result=verify(ZIP)
    with (DOWNLOADS/(NAME+'.verification.json')).open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    with (DOWNLOADS/'LeafLab_Expert_Additions_Prompt_2026-10-29.md').open('xb') as f:f.write(payload['SHORT_PROMPT.md'])
    print(json.dumps(result,indent=2));print('OUTLINE',json.dumps({k:v for k,v in plan.items() if k!='slides'}))


if __name__=='__main__': build()
