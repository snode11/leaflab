"""Versioned exploratory protocol and metadata validation; no image/model imports."""
import hashlib
import itertools
import json
from pathlib import PurePosixPath
import re

LABELS=('early_blight','late_blight','leaf_mold')
VARIANTS=('original','leaf_only','background_only','disease_removed','control_removed','disease_crop','blank','mismatched')
PROTOCOL='leaf_evidence_audit_v1'
AUTO_PROTOCOL='leaf_evidence_disease_audit_v2'


def variants(protocol):
    require(protocol in (PROTOCOL,AUTO_PROTOCOL),'Unknown audit protocol')
    return tuple(v for v in VARIANTS if protocol==PROTOCOL or v not in ('leaf_only','background_only'))


def validate_annotation(annotation,protocol):
    if protocol==AUTO_PROTOCOL:
        require(annotation['reviewed'] is False and annotation['mode']=='published_disease_only',
                'Published-mask audit must not claim new human review')
        require(annotation['control_domain']=='outside_published_disease_annotation', 'Wrong control domain')
        text(annotation['native_revision']);sha(annotation['queue_sha256'])
    else:require(annotation['reviewed'] is True,'Reviewed masks required')
    text(annotation['reviewer']);text(annotation['uncertainty'],2000)


def require(value,message='Invalid evidence audit'):
    if not value:raise ValueError(message)


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)


def digest(value):return hashlib.sha256(canonical(value).encode()).hexdigest()


def sha(value):
    require(type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None,'Invalid SHA256')
    return value


def text(value,limit=300):
    require(type(value) is str and 0<len(value)<=limit and all(ord(c)>=32 for c in value),'Invalid audit text')
    return value


def ident(value):
    require(type(value) is str and re.fullmatch('[A-Za-z0-9_-]{1,80}',value) is not None,'Invalid identifier')
    return value


def relative(value):
    text(value,500);p=PurePosixPath(value)
    require(not p.is_absolute() and '..' not in p.parts and p.as_posix()==value and ':' not in value and '\\' not in value,'Unsafe audit path')
    return value


def decode(raw):
    def unique(pairs):
        result={}
        for k,v in pairs:
            require(k not in result,'Duplicate JSON key');result[k]=v
        return result
    return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda x:require(False,'Nonfinite JSON'))


def validate_manifest(m):
    protocol=m.get('protocol',PROTOCOL);variants(protocol)
    require(m['schema_version']==1 and m['kind'] in ('generated','development') and m['scope']=='development_only','Development-only manifest required')
    require(type(m['items']) is list and 2<=len(m['items'])<=300,'Need 2–300 reviewed leaves')
    require(type(m['conditions']) is list and 1<=len(m['conditions'])<=8,'Need 1–8 conditions')
    ids=set();pixels=set();groups={}
    for row in m['items']:
        ident(row['id']);text(row['group_id']);text(row['source']);require(row['label'] in LABELS)
        require(row['id'] not in ids and row['image']['sha256'] not in pixels,'Duplicate original image');ids.add(row['id']);pixels.add(row['image']['sha256'])
        old=groups.setdefault(row['group_id'],(row['source'],row['label']))
        require(old==(row['source'],row['label']),'Original-leaf group conflicts')
        require(row.get('role','development')=='development','Held-test use is not admitted')
        for key in (('image','leaf_mask','disease_mask') if protocol==PROTOCOL else ('image','disease_mask')):
            relative(row[key]['path']);sha(row[key]['sha256'])
        validate_annotation(row['annotation'],protocol)
    cids=set()
    for c in m['conditions']:
        ident(c['id']);require(c['id'] not in cids,'Duplicate condition');cids.add(c['id'])
        text(c['title']);text(c['model_id']);sha(c['checkpoint_sha256']);sha(c['recipe_sha256'])
    return m


def make_slots(items,conditions,protocol=PROTOCOL):
    slots=[]
    for condition in conditions:
        for item in items:
            trials=[(v,LABELS,'names') for v in variants(protocol)]
            trials += [('original',o,'names') for o in itertools.permutations(LABELS) if o!=LABELS]
            trials += [('original',LABELS,'ids')]
            for index,(variant,order,fmt) in enumerate(trials):
                prompt=('Classify the tomato leaf disease. Return exactly one listed label and no explanation.\nChoose exactly one label for this leaf image:\n'+'\n'.join(order)) if fmt=='names' else ('Classify the tomato leaf disease. Return exactly one answer ID (A, B or C), with no explanation.\n'+'\n'.join(f'{key} = {label}' for key,label in zip('ABC',order)))
                slots.append(dict(id=f"{item['id']}--{condition['id']}--{index}",item_id=item['id'],condition=condition['id'],variant=variant,order=list(order),answer_format=fmt,image_sha256=item['variants'][variant],prompt=prompt,prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest()))
    return slots


def validate_bundle(b):
    protocol=b['protocol'];allowed=variants(protocol)
    require(b['schema_version']==1 and b['kind'] in ('generated','development') and b['scope']=='development_only')
    sha(b['manifest_sha256']);require(2<=len(b['items'])<=300 and 1<=len(b['conditions'])<=8)
    require(len({r['id'] for r in b['items']})==len(b['items']),'Duplicate bundle leaf')
    require(len({r['id'] for r in b['conditions']})==len(b['conditions']),'Duplicate bundle condition')
    for c in b['conditions']:
        ident(c['id']);text(c['title']);text(c['model_id']);sha(c['checkpoint_sha256']);sha(c['recipe_sha256'])
    items={r['id']:r for r in b['items']}
    for row in b['items']:
        ident(row['id']);text(row['group_id']);text(row['source']);require(row['label'] in LABELS)
        sha(row['original_sha256']);require(set(row['variants'])==set(allowed))
        validate_annotation(row['annotation'],protocol)
        for key in (('leaf_mask_sha256','disease_mask_sha256','control_mask_sha256') if protocol==PROTOCOL else ('disease_mask_sha256','control_mask_sha256')):sha(row[key])
        counts=row['mask_pixels'];require(all(type(v) is int and v>0 for v in counts.values()))
        require(counts['disease']==counts['control'] and counts['leaf' if protocol==PROTOCOL else 'image']>=2*counts['disease'])
        other=items[row['mismatch_item_id']]
        require(other['label']!=row['label'] and other['group_id']!=row['group_id'])
        require(row['variants']['mismatched']==other['variants']['original'])
        for value in row['variants'].values():sha(value);require(value in b['images'])
    for key,entry in b['images'].items():
        sha(key);require(entry['sha256']==key and entry['path']==f'images/{key}.png')
        require(type(entry['bytes']) is int and 0<entry['bytes']<=16*2**20)
    require(b['slots']==make_slots(b['items'],b['conditions'],protocol),'Slot/prompt schedule differs')
    return b


def parse(raw,slot):
    if slot['answer_format']=='ids':
        return slot['order']['ABC'.index(raw)] if type(raw) is str and raw in ('A','B','C') else None
    # Reuse the retained exact parser, not a more permissive repair of old output.
    from experiments.leaf_reference.qwen_runtime import parse_label
    return parse_label(raw)
