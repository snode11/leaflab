"""Bounded JSON study import and append-only history. No ML/image imports.

Verification means source-byte bindings and independently recomputed metadata,
not independent observation of native execution or approval of a winning model.
Only an operator CLI imports files; HTTP exposes a read-only catalog.
"""
import argparse
from collections import Counter
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import time

from leaflab.recognition import balanced_results as balanced
from leaflab.storage.files import identity as file_identity
from ._frozen.score.protocol import digest, encoded, pin, require, valid_pin

STUDIES=('balanced_v2','score_adjustment','crop_screen')
STORE=Path('outputs/leaf_recognition/study_records')
LIMIT=16*1024**2
PROTOCOL_PINS={
    'score_adjustment':'0267c8fb7c8a0c57ab657faded13a7919af53298f0d5d31a3e786250a4804a9a',
    'crop_screen':'b416155be754f85d89e559408f86f1f190c64d1fb613a6e1eadca29ed0394536',
}


def loads(raw):
    def pairs(rows):
        value={}
        for key,item in rows:
            require(key not in value,'duplicate JSON field');value[key]=item
        return value
    return json.loads(raw,object_pairs_hook=pairs,
                      parse_constant=lambda _:require(False,'nonfinite JSON'))


def safe_bytes(path):
    path=Path(path).absolute()
    require(path.resolve()==path,'symlink path refused')
    before=path.lstat();require(stat.S_ISREG(before.st_mode) and before.st_size<=LIMIT,'invalid or oversized file')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        require(file_identity(os.fstat(stream.fileno()))==file_identity(before),'source changed before reading')
        raw=stream.read(LIMIT+1)
        require(file_identity(os.fstat(stream.fileno()))==file_identity(before) and len(raw)==before.st_size,
                'source changed during reading')
    return raw


def read(path):return loads(safe_bytes(path))


def awaiting(study):
    require(study in STUDIES,'unknown study')
    return dict(schema='leaflab_study_record_v1',study=study,run_id='awaiting',kind='real',status='awaiting',
        evidence=dict(status='unverified',scope='No result imported.'),identity={},population={},cases=[],
        methods=[],contrasts=[],limitations=['No result has been imported. No inference starts while browsing.'])


def snapshot(source,destination,*,complete=True):
    """Copy only finite metadata to an immutable verification snapshot."""
    source=Path(source).absolute()
    require(source.is_dir() and source.resolve()==source,'unsafe study directory')
    files={};total=0
    for base,dirs,names in os.walk(source,followlinks=False):
        require(all(not (Path(base)/d).is_symlink() for d in dirs),'symlink directory refused')
        require(len(dirs)<=4 and len(files)+len(names)<=128,'too many study files')
        for name in sorted(names):
            path=Path(base)/name
            require(not path.is_symlink(),'symlink file refused')
            # Native weights are deliberately not opened on this computer.
            if path.suffix not in ('.json','.jsonl','.log','.txt'):continue
            rel=path.relative_to(source);require(len(rel.parts)<=2,'study path too deep')
            raw=safe_bytes(path);total+=len(raw);require(total<=64*1024**2,'study metadata exceeds limit')
            if path.suffix=='.json':loads(raw)
            elif path.suffix=='.jsonl' and complete:
                for line in raw.splitlines():loads(line)
            dest=destination/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
            files[rel.as_posix()]=pin(raw)
    require(files,'empty study');return files


def balanced_record(root,complete):
    manifest=read(root/'manifest.json');items=manifest['items']
    rows=[i for i in items if i['role']!='fit'];require(len(rows)==138,'balanced population differs')
    require(manifest['kind']=='real','balanced importer expects the retained real manifest')
    identity=dict(population_sha256=digest(rows),manifest_sha256=pin(safe_bytes(root/'manifest.json'))['sha256'],
                  checkpoints={},seeds=list(balanced.SEEDS),scoring='historical_greedy_generation')
    require(identity['manifest_sha256']=='bd43a01b35807f5937bd360eb3989a5b1b072a0a36fc4a0080b8740fded45089',
            'not the retained balanced study population')
    value=dict(identity=identity,population=dict(unique_photos=138,partitions=dict(Counter(r['role'] for r in rows))),
        methods=list(balanced.CONDITIONS),default_partition='all',default_baseline='balanced_uniform',
        default_alternative='balanced_guided',cases=[],contrasts=[
            dict(baseline=b,alternative=a,purpose=p) for a,b,p in [
            ('balanced_guided','balanced_uniform','Spatial guidance with class balance fixed'),
            ('balanced_guided','balanced_shuffled','Meaningful versus shuffled guidance'),
            ('equal_guided','equal_uniform','Spatial guidance without class balance'),
            ('balanced_uniform','equal_uniform','Class-balancing effect')]],
        limitations=['Exposed development, not a held-out test.','Seeds reuse the same 138 photos.',
                     'Completed does not mean improved; guidance has no demonstrated consistent benefit.'])
    if not complete:return value
    pins=read(root/'source-pins.json')
    for name,expected in pins.items():
        require(Path(name).name==name and pin(safe_bytes(root/name))==expected,'saved source pin differs')
    names=[f'{s}-{c}' for s in balanced.SEEDS for c in balanced.CONDITIONS]
    results={n:read(root/(n+'.json')) for n in names}
    report=balanced.summarize(manifest,results);balanced.check_completed(read(root/'completed.json'),results,report)
    require(report==read(root/'comparison.json'),'balanced comparison differs')
    audit=read(root/'independent-audit.json');inv=read(root/'inventory.json')
    require(pin(safe_bytes(root/'independent-audit.json'))['sha256']=='11e11bf42b24cdd8b318cd218458860c51acd941e5a7a045b5e1b148812456d0',
            'not the retained native audit')
    require(audit['manifest_sha256']==identity['manifest_sha256'] and audit['inventory']==pin(safe_bytes(root/'inventory.json')),
            'audit population/inventory differs')
    require(audit['checkpoint_validation']=='all_15_provenance_shape_dtype_finite_pass'
            and read(root/'run1.exit.json')['status']=='completed','native completion audit missing')
    entries={v['path']:v for v in inv['files']};require(set(audit['checkpoint_pins'])==set(names),'checkpoint family differs')
    for name in names:
        require({k:v for k,v in entries[name+'.pt'].items() if k!='path'}==audit['checkpoint_pins'][name]
                and valid_pin(audit['checkpoint_pins'][name]),'checkpoint pin differs')
        require({k:v for k,v in entries[name+'.json'].items() if k!='path'}==pin(safe_bytes(root/(name+'.json'))),
                'prediction inventory differs')
    identity['checkpoints']=audit['checkpoint_pins']
    value['cases']=[dict(image_id=r['image_id'],truth=r['truth'],dataset=r['dataset'],partition=r['role'],seed=s,
                         checkpoint=f'{s}-all-conditions',predictions=r['predictions'][str(s)])
                    for s in balanced.SEEDS for r in report['cases']]
    value['limitations']=report['limitations'];return value


def diagnostic_record(study,root,complete):
    from ._frozen.score import protocol as score_protocol
    from ._frozen.crop import protocol as crop_protocol
    protocol=read(root/'protocol.json')
    (score_protocol if study=='score_adjustment' else crop_protocol).validate_protocol(protocol)
    if protocol['kind']=='real':
        require(digest(protocol)==PROTOCOL_PINS[study],'not the frozen real study protocol')
    parent=protocol if study=='score_adjustment' else protocol['parent']
    population=parent['calibration']+parent['evaluation'];by_id={r['image_id']:r for r in population}
    names=protocol['checkpoint_names']
    value=dict(identity=dict(protocol_sha256=digest(protocol),population_sha256=digest(population),
        checkpoints={n:parent['checkpoint_pins'][n] for n in names},seeds=[17,29,43],scoring=protocol['scoring']),
        population=dict(unique_photos=len(population),partitions={k:len(parent[k]) for k in ('calibration','evaluation')}),
        cases=[],limitations=protocol['limitations'],default_partition='evaluation' if study=='score_adjustment' else 'all')
    if study=='score_adjustment':
        value.update(methods=['archived_greedy','zero_offset','adjusted'],default_baseline='zero_offset',default_alternative='adjusted',
            contrasts=[dict(baseline='archived_greedy',alternative='zero_offset',purpose='Scoring-procedure change'),
                       dict(baseline='zero_offset',alternative='adjusted',purpose='Offset effect')])
    else:
        value.update(methods=['original','wider','max_separation'],default_baseline='original',default_alternative='wider',
            contrasts=[dict(baseline='original',alternative=r,purpose='Automatic crop rule versus freshly likelihood-scored original pair')
                       for r in ('wider','max_separation')])
    if not complete:return value
    if study=='score_adjustment':
        from ._frozen.score.workflow import verify_output
    else:
        from ._frozen.crop.workflow import verify_output
    verify_output(root)  # Reuses the frozen verifier, including raw score → metric recomputation.
    report=read(root/'comparison.json')
    if study=='score_adjustment':
        for r in report['cases']:
            item=by_id[r['image_id']]
            require(item['role']=='audit','calibration cannot enter evaluation')
            for name,predictions in r['predictions'].items():
                value['cases'].append(dict(image_id=r['image_id'],truth=r['truth'],dataset=item['dataset_id'],
                    partition='evaluation',seed=int(name.split('-')[0]),checkpoint=name,predictions=predictions))
        value['additional_contrasts']=dict(primary=report['primary_adjusted_equal_vs_unadjusted_balanced'],
            both_adjusted=report['adjusted_equal_vs_adjusted_balanced'])
    else:
        geometry={p['image_id']:p for p in protocol['photos']}
        for r in report['cases']:
            item=by_id[r['image_id']];g=geometry[r['image_id']]
            value['cases'].append(dict(image_id=r['image_id'],truth=r['truth'],dataset=item['dataset_id'],
                partition='evaluation' if item['role']=='audit' else 'calibration',seed=int(r['checkpoint'].split('-')[0]),checkpoint=r['checkpoint'],
                predictions=dict(original=r['original'],**r['rules']),
                oracle_correct=bool(r['correct_pairs']),pair_count=r['pair_count'],correct_pairs=r['correct_pairs'],
                geometry=dict(width=g['geometry']['width'],height=g['geometry']['height'],boxes=g['pool']['boxes'],rules=g['pool']['rules']),
                diagnostic=dict(partner_dependence=r['partner_dependence'],fixed_disease_interactions=r['fixed_disease_interactions'])))
    return value


def inspect_run(study,source,*,run_id,status='complete'):
    require(study in STUDIES and status in ('running','complete','incomplete','failed'),'unsupported study/status')
    require(re.fullmatch('[a-zA-Z0-9_-]{1,80}',run_id or '') is not None,'invalid run id')
    with tempfile.TemporaryDirectory(prefix='leaflab-study-') as scratch:
        root=Path(scratch).resolve();sources=snapshot(source,root,complete=status=='complete')
        failed=(root/'failed.json').exists()
        require(not failed or status=='failed','failure marker conflicts with status')
        require(status=='complete' or not (root/'completed.json').exists(),'completion marker conflicts with status')
        result=awaiting(study);result.update(run_id=run_id,status=status)
        result.update(balanced_record(root,status=='complete') if study=='balanced_v2'
                      else diagnostic_record(study,root,status=='complete'))
        result['kind']=read(root/('manifest.json' if study=='balanced_v2' else 'protocol.json'))['kind']
        result['evidence']=dict(status='passed' if status=='complete' else 'unverified',
            scope='Saved byte bindings and recomputed JSON metrics; not a live-backend or independent native-execution check.'
                  if status=='complete' else 'Partial run retained. No completed headline metrics.',
            source_digest=digest(sources),files=sources)
        result['coverage']={n:read(root/n) for n in ('progress.json','partial-coverage.json') if (root/n).exists()}
        result['logs']={p.name:safe_bytes(p)[:16384].decode('utf8',errors='replace') for p in root.iterdir()
                        if p.suffix=='.log' or p.name in ('failed.json','partial-coverage-unavailable.json')}
        return result


def validate_record(r):
    require(r.get('schema')=='leaflab_study_record_v1' and r['study'] in STUDIES and r['kind'] in ('real','generated'), 'bad record type')
    require(re.fullmatch('[a-zA-Z0-9_-]{1,80}',r['run_id']) is not None,'bad record identity')
    require(r['status'] in ('awaiting','running','complete','incomplete','failed') and
            r['evidence']['status'] in ('unverified','passed','failed'),'bad record state')
    require((r['status']=='complete' and r['evidence']['status']=='passed') or not r['cases'],'partial metrics forbidden')
    encoded(r)


def save_record(project,record):
    validate_record(record)
    root=Path(project).resolve()/STORE/record['kind']/record['study']/record['run_id']
    root.mkdir(parents=True,exist_ok=True);require(root.resolve()==root,'unsafe store path')
    with (root/'.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        for oldpath in root.glob('*.json'):
            old=read(oldpath);require(digest(old['record'])==old['sha256'],'existing record corrupt')
            previous=old['record']
            if previous==record:return oldpath
            require(previous['identity']==record['identity'],'conflicting study identity')
            require(previous['status'] not in ('complete','failed'),'terminal run is immutable; use a new explicit run ID')
        sha=digest(record);path=root/(sha+'.json')
        wrapper=dict(record=record,sha256=sha,imported_epoch=time.time())
        with tempfile.NamedTemporaryFile(dir=root,prefix='.pending-',delete=False) as stream:
            temporary=Path(stream.name);stream.write(encoded(wrapper));stream.flush();os.fsync(stream.fileno())
        try:os.link(temporary,path)  # Atomic, refuses overwrite.
        finally:temporary.unlink()
    return path


def catalog(project,*,kind='real'):
    require(kind in ('real','generated'),'unknown evidence namespace')
    root=Path(project).resolve()/STORE/kind;records=[]
    for path in sorted(root.glob('*/*/*.json')):
        try:
            wrapper=read(path);record=wrapper['record'];validate_record(record)
            require(record['kind']==kind and record['study']==path.parent.parent.name and record['run_id']==path.parent.name
                    and digest(record)==wrapper['sha256']==path.stem,'record checksum/identity differs')
            records.append(dict(record,record_sha256=wrapper['sha256'],imported_epoch=wrapper['imported_epoch']))
        except (OSError,ValueError,KeyError,TypeError):
            if path.parent.parent.name not in STUDIES:continue
            record=awaiting(path.parent.parent.name)
            record.update(kind=kind,run_id=path.parent.name,status='incomplete',
                          evidence=dict(status='failed',scope='Saved record failed integrity verification. Metrics withheld.'))
            records.append(record)
    records.sort(key=lambda r:r.get('imported_epoch',0),reverse=True)
    if kind=='real':
        for study in STUDIES:
            if not any(r['study']==study for r in records):records.append(awaiting(study))
    return dict(schema='leaflab_study_catalog_v1',kind=kind,records=records)


def main():
    parser=argparse.ArgumentParser(description='Import saved metadata only; never starts inference.')
    parser.add_argument('--project',type=Path,required=True);parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--study',choices=STUDIES,required=True);parser.add_argument('--run-id',required=True)
    parser.add_argument('--status',choices=('complete','running','incomplete','failed'),default='complete')
    args=parser.parse_args()
    record=inspect_run(args.study,args.source,run_id=args.run_id,status=args.status)
    print(save_record(args.project,record))


if __name__=='__main__':main()
