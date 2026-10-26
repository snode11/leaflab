"""Additive development roles and exact historical prediction reuse; metadata only."""
from collections import defaultdict
from pathlib import PurePosixPath
from .contracts import LABELS,array,digest,identity,name,require


def development_roles(source,comparison,seed=17):
    require(type(seed) is int and 0<=seed<2**32,'invalid seed')
    refs=[];queries=[];ids=set();groups={}
    for manifest,allowed in ((source,('train','validation')),(comparison,('external','test'))):
        require(manifest['labels']==list(LABELS),'historical label order differs')
        require(type(manifest['items']) is list and len(manifest['items'])<=10000,'bounded metadata required')
        for item in manifest['items']:
            require(item['eligibility']=='leaf' and item['split'] in allowed,'ineligible historical role')
            require(item['label_id'] in LABELS,'unknown label')
            for key in ('image_id','group_id','dataset_id'):name(item[key])
            identity(item['image_sha256'])
            path=PurePosixPath(item['image_path'])
            require(not path.is_absolute() and '..' not in path.parts and path.parts and
                    str(path)==item['image_path'] and '\\' not in str(path),'unsafe image path')
            require(item['image_id'] not in ids,'duplicate image identity')
            ids.add(item['image_id'])
            stratum=(item['dataset_id'],item['label_id'])
            require(groups.setdefault(item['group_id'],stratum)==stratum,'conflicting related group source/label')
            row=dict(sample_id=item['image_id'],group_id=item['group_id'],image_sha256=item['image_sha256'],
                image_path=str(path),source=item['dataset_id'],label=LABELS.index(item['label_id']),
                original_split=item['split'],exposed=True)
            (refs if item['split']=='train' else queries).append(row)
    require(refs and queries,'reference and development populations required')
    reference_content={};aliases=[]
    for ref in sorted(refs,key=lambda r:r['sample_id']):
        previous=reference_content.setdefault(ref['image_sha256'],ref)
        if previous!=ref:
            require(all(previous[k]==ref[k] for k in ('group_id','source','label')),'conflicting reference content alias')
            aliases.append(dict(sample_id=ref['sample_id'],canonical_id=previous['sample_id'],image_sha256=ref['image_sha256']))
    refs=list(reference_content.values())
    require(len({r['image_sha256'] for r in queries})==len(queries),'duplicate query content')
    ref_groups={r['group_id'] for r in refs};ref_sha={r['image_sha256'] for r in refs}
    excluded=[];eligible=[]
    for row in queries:
        if row['group_id'] in ref_groups or row['image_sha256'] in ref_sha:
            excluded.append(dict(row,reason='reference_group_or_content_overlap'))
        else:eligible.append(row)
    strata=defaultdict(set)
    for row in eligible:strata[(row['source'],row['label'])].add(row['group_id'])
    assignments={};sparse=[]
    for stratum,group_ids in sorted(strata.items()):
        ordered=sorted(group_ids,key=lambda g:(digest([seed,g]),g));n=len(ordered)
        fit=min(max(1,int(n*.6)),max(1,n-2));tune=1 if n==2 else max(1,int(n*.2)) if n>=3 else 0
        for i,g in enumerate(ordered):assignments[g]='fit' if i<fit else 'tune' if i<fit+tune else 'calibration'
        if n<3:sparse.append(dict(source=stratum[0],label=stratum[1],groups=n,
            missing_roles=['tune','calibration'] if n==1 else ['calibration']))
    for row in eligible:row['role']=assignments[row['group_id']]
    for row in refs:row['role']='reference'
    counts=defaultdict(int)
    for row in eligible:counts[(row['role'],row['source'],row['label'])]+=1
    return dict(schema_version=1,kind='development',seed=seed,
        rule='source/class-stratified related groups, SHA256(seed,group), floor 60/20/rest with >=1 each when >=3 groups; smaller strata Fit then Tune; no prediction use',
        references=sorted(refs,key=lambda r:r['sample_id']),queries=sorted(eligible,key=lambda r:r['sample_id']),
        excluded=sorted(excluded,key=lambda r:r['sample_id']),reference_aliases=aliases,
        counts=[dict(role=k[0],source=k[1],label=k[2],n=v) for k,v in sorted(counts.items())],
        sparse_strata=sparse,test_status='not_admitted',limitation='All query data were previously exposed. No independent final-test claim.')


def join_predictions(roles,predictions,receipt,*,checkpoint_sha256,predictions_sha256):
    """Caller must authenticate actual raw files against these pins before parsing."""
    identity(checkpoint_sha256);identity(predictions_sha256)
    require(receipt['checkpoint_sha256']==checkpoint_sha256 and receipt['predictions_sha256']==predictions_sha256,
            'frozen checkpoint/prediction lineage differs')
    queries={r['sample_id']:r for r in roles['queries']};available={};seen=set();support=defaultdict(lambda:dict(n=0,errors=0))
    for p in predictions:
        sid=p['image_id'];require(sid not in seen,'duplicate prediction');seen.add(sid)
        if sid not in queries:continue
        row=queries[sid]
        require(p['group_id']==row['group_id'] and p['image_sha256']==row['image_sha256'] and
            p['dataset_id']==row['source'] and p['label_id']==LABELS[row['label']], 'prediction identity/label differs')
        require(p['status']=='valid' and p['labels']==list(LABELS),'valid ordered prediction required')
        v=array(p['probabilities'],(3,));require((v>=0).all() and (v<=1).all() and abs(v.sum()-1)<1e-5,'invalid probabilities')
        available[sid]=v.tolist();cell=support[(row['role'],row['source'],row['label'])]
        cell['n']+=1;cell['errors']+=int(v.argmax()!=row['label'])
    return dict(available=available,missing_ids=sorted(set(queries)-set(available)),
        support=[dict(role=k[0],source=k[1],label=k[2],**v) for k,v in sorted(support.items())],
        checkpoint_sha256=checkpoint_sha256,predictions_sha256=predictions_sha256)


def historical_predictions(rows,receipt,*,checkpoint_sha256,raw_sha256):
    """Explicit adapter for the two retained final-classifier stream schemas."""
    require(receipt.get('complete') is True and receipt['checkpoint_sha256']==checkpoint_sha256,
            'historical receipt is incomplete or checkpoint differs')
    compact='output_sha256' in receipt
    expected=receipt['output_sha256'] if compact else receipt['outputs']['predictions.jsonl']
    require(expected==raw_sha256 and len(rows)==receipt['images' if compact else 'n_predictions'],
            'historical prediction stream/count differs')
    out=[]
    for row in rows:
        if compact:
            require(row.get('synthetic') is False and row['checkpoint_sha256']==checkpoint_sha256 and
                row.get('method_id')=='leaf_cross_source_runtime_prediction_v1','historical Compact lineage differs')
            out.append(dict(row,status='valid'))
        else:
            require(receipt.get('stage')=='predict' and receipt.get('fold') is None and
                row.get('fold') is None and row.get('arm')==receipt['arm'] and
                row.get('actual_seed')==receipt['actual_seed'],'historical DINO lineage differs')
            out.append(dict(row))
    return out,dict(checkpoint_sha256=checkpoint_sha256,predictions_sha256=raw_sha256)
