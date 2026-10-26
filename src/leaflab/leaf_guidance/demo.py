"""Saved development demo export and model-free, pinned app reads.

No automatic promotion to a deployment policy; no live inference in HTTP reads.
"""
import json
from pathlib import Path
from .contracts import require,validate_pack,canonical,digest
from .inventory import unique
from leaflab.storage.files import read_bytes,safe_path

ADMISSION='outputs/leaf_guidance/demo_admission.json'


def export(pack,bundles,*,primary='qwen'):
    from .runtime import predict
    validate_pack(pack);require(primary in bundles,'primary condition missing')
    items=[]
    for row in pack['rows']:
        if row['role'] not in ('tune','calibration'):continue
        conditions={name:predict(bundle,row,profile=pack['profile']) for name,bundle in bundles.items()}
        prediction=max(range(3),key=lambda i:row['probabilities'][i])
        items.append(dict(sample_id=row['sample_id'],image_sha256=row['image_sha256'],role=row['role'],
            source=row['source'],label=row['label'],predicted_label=prediction,correct=prediction==row['label'],
            probabilities=row['probabilities'],confidence_review_score=1-max(row['probabilities']),
            primary=conditions[primary],conditions={k:dict(error_score=v['error_score'],decision=v['decision']) for k,v in conditions.items()},
            references=[{k:r[k] for k in ('sample_id','image_sha256','label')} for r in row['references']]))
    return dict(schema_version=1,kind=pack['kind'],scope='development_only',profile=pack['profile'],
        primary_condition=primary,selection='all Tune and Calibration rows; no outcome-based selection',
        bundles={name:digest(bundle) for name,bundle in bundles.items()},items=items,
        notice='Development examples, not an independent test. Tune selected checkpoints; Calibration set thresholds. '
            'Scores are not calibrated probabilities. Region attention is not lesion localisation or a causal explanation.')


def _admission(root):
    path=safe_path(Path(root).absolute())/ADMISSION
    if not path.exists():return None
    value=json.loads(read_bytes(path,2**20),object_pairs_hook=unique)
    require(value['schema_version']==1 and value['scope']=='development_only','development demo admission required')
    return value


def _read(root,entry,limit):
    relative=Path(entry['path'])
    require(not relative.is_absolute() and '..' not in relative.parts,'unsafe demo path')
    return read_bytes(safe_path(Path(root).absolute())/relative,limit,entry['sha256'])


def read_report(root):
    admission=_admission(root)
    if admission is None:return dict(status='not_trained_or_admitted')
    report=json.loads(_read(root,admission['report'],32*2**20),object_pairs_hook=unique)
    require(report['schema_version']==1 and report['scope']=='development_only'
        and report['kind'] in ('generated','development'),'invalid demo report')
    return dict(status='available',report=report)


def read_image(root,sha):
    require(type(sha) is str and len(sha)==64 and all(c in '0123456789abcdef' for c in sha),'invalid demo image')
    admission=_admission(root);require(admission is not None and sha in admission['images'],'image not inventoried')
    entry=admission['images'][sha];require(entry['sha256']==sha,'image binding differs')
    return _read(root,entry,8*2**20)


def admit(root,training,roles,image_root):
    """Explicit development-view admission after result custody; no policy promotion."""
    import hashlib
    root=safe_path(Path(root).absolute());training=safe_path(Path(training).absolute());image_root=safe_path(Path(image_root).absolute())
    target=root/ADMISSION;require(not target.exists(),'demo admission already exists; preserve it and review replacement explicitly')
    require((training/'completion.json').is_file(),'completed development training required')
    completion=json.loads(read_bytes(training/'completion.json',2**20),object_pairs_hook=unique)
    require(completion['status']=='complete' and completion['kind']=='development','completed development training required')
    demo_pin=completion['files']['demo.json']
    raw=read_bytes(training/'demo.json',32*2**20,demo_pin['sha256']);require(len(raw)==demo_pin['bytes'],'demo size differs')
    report=json.loads(raw,object_pairs_hook=unique)
    require(report['kind']=='development' and report['scope']=='development_only','real development report required')
    for name,sha in report['bundles'].items():
        require(name in ('labels_only','qwen','gemma','pixtral','qwen_shuffled','gemma_shuffled','pixtral_shuffled'),'unknown demo condition')
        pin=completion['files'][name+'.json'];bundle=json.loads(read_bytes(training/(name+'.json'),16*2**20,pin['sha256']),object_pairs_hook=unique)
        require(digest(bundle)==sha and canonical(bundle['profile'])==canonical(report['profile']),'demo student/profile differs')
    records={r['sample_id']:r for r in roles['queries']+roles['references']};images={}
    for item in report['items']:
        require(item['role'] in ('tune','calibration'),'demo population differs')
        for value in [item]+item['references']:
            record=records[value['sample_id']];require(record['image_sha256']==value['image_sha256'],'demo image lineage differs')
            sha=value['image_sha256']
            if sha in images:continue
            rel=Path(record['image_path']);require(not rel.is_absolute() and '..' not in rel.parts,'unsafe demo image path')
            path=image_root/rel;data=read_bytes(path,8*2**20,sha)
            images[sha]=dict(path=str(path.relative_to(root)),sha256=sha,bytes=len(data))
    admission=dict(schema_version=1,scope='development_only',report=dict(path=str((training/'demo.json').relative_to(root)),
        sha256=hashlib.sha256(raw).hexdigest()),images=images,policy_promoted=False)
    target.parent.mkdir(parents=True,exist_ok=True)
    with target.open('x') as stream:stream.write(canonical(admission)+'\n')
    require(read_report(root)['report']==report,'demo readback differs')
    return admission


if __name__=='__main__':
    import argparse
    from .inventory import pinned
    parser=argparse.ArgumentParser(description='Explicitly admit a preserved real development run for model-free browsing.')
    for key in ('root','training','roles','image-root'):parser.add_argument('--'+key,type=Path,required=True)
    parser.add_argument('--roles-sha256',required=True)
    args=parser.parse_args();roles=pinned(dict(path=str(args.roles.absolute()),sha256=args.roles_sha256),args.root)
    result=admit(args.root,args.training,roles,args.image_root)
    print(json.dumps(dict(status='development_demo_admitted',images=len(result['images']),policy_promoted=False)))
