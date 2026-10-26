"""Closed cached-feature boundary, separate from historical anomaly contracts."""
import hashlib
import json
import re

import numpy as np

LABELS=('early_blight','late_blight','leaf_mold')
TEACHERS=('qwen','gemma','pixtral')
ROLES=('fit','tune','calibration','test')
RECIPE='leaf-four-regions-v1'


def require(value,message):
    if not value: raise ValueError(message)


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def identity(value):
    require(type(value) is str and re.fullmatch('[0-9a-f]{64}',value),'SHA256 identity required')


def name(value):
    require(type(value) is str and 0<len(value)<=200,'bounded identity required')


def array(value,shape):
    require(type(value) is list,'numeric list required')
    a=np.asarray(value)
    require(a.shape==shape and a.dtype.kind in 'if' and np.isfinite(a).all(),'finite feature/target shape required')
    require(not any(type(x) is bool for x in np.asarray(value,dtype=object).flat),'Boolean numeric value refused')
    return a.astype(np.float64)


def validate_features(row):
    require(type(row) is dict,'feature row required')
    for key in ('sample_id','group_id','source'): name(row[key])
    identity(row['image_sha256'])
    d=len(row['global_feature'])
    require(1<=d<=4096,'feature dimension out of bounds')
    array(row['global_feature'],(d,)); array(row['regions'],(4,d))
    p=array(row['probabilities'],(3,))
    require((p>=0).all() and (p<=1).all() and abs(p.sum()-1)<1e-5,'ordered probabilities required')
    refs=row['references']
    require(type(refs) is list and len(refs)==3,'one reference per disease required')
    for c,ref in enumerate(refs):
        require(type(ref) is dict and set(ref)=={'sample_id','group_id','image_sha256','role','label','regions'},'reference fields differ')
        for key in ('sample_id','group_id'): name(ref[key])
        identity(ref['image_sha256'])
        require(ref['role']=='reference' and type(ref['label']) is int and ref['label']==c,'reference class order differs')
        require(ref['sample_id']!=row['sample_id'] and ref['group_id']!=row['group_id'] and
                ref['image_sha256']!=row['image_sha256'],'query is its own reference')
        array(ref['regions'],(4,d))
    require(len({r['group_id'] for r in refs})==3,'reference groups must be distinct')
    return d


def validate_pack(pack):
    require(type(pack) is dict and set(pack)=={'schema_version','kind','profile','rows'},'pack fields differ')
    require(type(pack['schema_version']) is int and pack['schema_version']==1,'pack version differs')
    require(pack['kind'] in ('generated','development'),'generated/development kind required')
    p=pack['profile']
    require(type(p) is dict and set(p)=={'classifier','classifier_sha256','encoder_sha256','feature_recipe','teacher_pins'},'profile fields differ')
    require(p['classifier'] in ('compact','dino') and p['feature_recipe']==RECIPE,'frozen leaf profile required')
    for key in ('classifier_sha256','encoder_sha256'): identity(p[key])
    require(type(p['teacher_pins']) is dict and set(p['teacher_pins'])==set(TEACHERS),'three teacher pins required')
    for value in p['teacher_pins'].values(): identity(value)
    require(type(pack['rows']) is list and 1<=len(pack['rows'])<=10000,'bounded rows required')
    ids=set(); content=set(); group_roles={}; reference_values={}; reference_ids={}; ref_groups=set(); ref_content=set(); dims=set()
    for row in pack['rows']:
        require(type(row) is dict and set(row)=={'sample_id','group_id','source','role','exposed','image_sha256','label',
            'probabilities','global_feature','regions','references','guidance'},'row fields differ')
        dims.add(validate_features(row))
        require(row['role'] in ROLES and type(row['exposed']) is bool,'role/exposure required')
        require(row['role']!='test' or not row['exposed'],'exposed final test refused')
        require(type(row['label']) is int and 0<=row['label']<3,'ordered disease label required')
        require(row['sample_id'] not in ids and row['image_sha256'] not in content,'duplicate sample/content')
        ids.add(row['sample_id']); content.add(row['image_sha256'])
        prior=group_roles.setdefault(row['group_id'],row['role'])
        require(prior==row['role'],'related group crosses roles')
        for ref in row['references']:
            key=ref['image_sha256']; raw=canonical(ref)
            require(reference_values.setdefault(key,raw)==raw,'inconsistent reference cache')
            require(reference_ids.setdefault(ref['sample_id'],key)==key,'reference identity has conflicting content')
            ref_groups.add(ref['group_id']); ref_content.add(key)
        require(type(row['guidance']) is dict and set(row['guidance'])<=set(TEACHERS),'teacher fields differ')
        for target in row['guidance'].values():
            require(type(target) is dict and set(target)=={'values','mask'},'target fields differ')
            values=array(target['values'],(12,3)); mask=np.asarray(target['mask'])
            require(mask.shape==(12,3) and mask.dtype.kind=='b','Boolean target mask required')
            require((values>=0).all() and (values<=1).all(),'bounded teacher targets required')
    require(len(dims)==1,'mixed feature dimensions')
    require(not ids&set(reference_ids) and not set(group_roles)&ref_groups and not content&ref_content,'reference bank overlaps query identities/groups/content')
    return pack
