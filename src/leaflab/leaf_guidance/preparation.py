"""Pure join from authenticated DINO token captures to leaf guidance inputs.

The caller supplies the source-training reference population and admitted image
identities. This module never discovers images, invokes teachers or fits a bank.
All boxes refer to the encoder's prepared 280x280 RGB, NOT the original image.
"""
import json
import numpy as np
from .contracts import array,identity,name,require,digest,TEACHERS,ROLES,validate_features
from .features import matches

BOXES=((0,0,.5,.5),(.5,0,1,.5),(0,.5,.5,1),(.5,.5,1,1))
IMAGE_SIZE=280
PROMPT=('Compare visible patterns in each query region with its paired reference region. '
        'For every numbered comparison return three independent scores between 0 and 1: '
        'visible support for the reference disease, visible contradiction, insufficient visual evidence. '
        'Use null for any score you cannot judge. Do not infer unseen symptoms or severity. '
        'Return JSON only with request_sha256 and values, a 12 by 3 array in comparison order. '
        'The source-training reference label is context, not proof that the query has that disease.')


def pooled(capture):
    for key in ('sample_id','group_id'):name(capture[key])
    identity(capture['image_sha256'])
    d=len(capture['cls']);require(1<=d<=4096,'capture dimension differs')
    cls=array(capture['cls'],(d,));patch=array(capture['patches'],(400,d))
    grid=patch.reshape(20,20,d)
    regions=np.stack([grid[y:y+10,x:x+10].mean((0,1)) for y,x in ((0,0),(0,10),(10,0),(10,10))])
    def unit(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-6)
    retrieval=np.r_[unit(cls),unit(unit(patch).mean(0))];norm=np.linalg.norm(retrieval)
    require(norm>1e-8,'zero retrieval feature')
    return cls,regions,retrieval/norm


def prepare_row(query,references,*,source,role,exposed,probabilities):
    return ReferenceIndex(references).prepare(query,source=source,role=role,exposed=exposed,probabilities=probabilities)


class ReferenceIndex:
    """Pool an immutable reference population once; no backbone or bank fitting."""
    def __init__(self,references):
        self.entries=[];seen=set()
        for ref in references:
            require(ref.get('role')=='reference','explicit source-training reference role required')
            require(type(ref.get('label')) is int and ref['label'] in range(3),'reference label differs')
            require(ref['sample_id'] not in seen,'duplicate reference identity');seen.add(ref['sample_id'])
            _,parts,vector=pooled(ref)
            self.entries.append(({k:ref[k] for k in ('sample_id','group_id','image_sha256','role','label')},parts,vector))

    def prepare(self,query,*,source,role,exposed,probabilities):
        return _indexed_row(query,self.entries,source=source,role=role,exposed=exposed,probabilities=probabilities)


def _indexed_row(query,entries,*,source,role,exposed,probabilities):
    require(role in ROLES and type(exposed) is bool,'role/exposure required')
    require(role!='test' or not exposed,'exposed final test refused')
    cls,regions,retrieval=pooled(query)
    ranked=[]
    for ref,parts,vector in entries:
        if any(ref[k]==query[k] for k in ('sample_id','group_id','image_sha256')):continue
        require(vector.shape==retrieval.shape,'reference dimensions differ')
        ranked.append((float(vector@retrieval),ref['sample_id'],ref,parts))
    ranked.sort(key=lambda v:(-v[0],v[1]));selected=[];used=set()
    for label in range(3):
        candidates=[v for v in ranked if v[2]['label']==label and v[2]['group_id'] not in used]
        require(candidates,'eligible reference missing for a disease')
        _,_,ref,parts=candidates[0];used.add(ref['group_id'])
        selected.append(dict(sample_id=ref['sample_id'],group_id=ref['group_id'],image_sha256=ref['image_sha256'],
            role='reference',label=label,regions=parts.tolist()))
    row=dict(sample_id=query['sample_id'],group_id=query['group_id'],image_sha256=query['image_sha256'],
        label=query['label'],source=source,role=role,exposed=exposed,probabilities=probabilities,
        global_feature=cls.tolist(),regions=regions.tolist(),references=selected,guidance={})
    validate_features(row)
    return row


def teacher_request(row,teacher,teacher_sha256):
    require(teacher in TEACHERS,'teacher differs');identity(teacher_sha256);validate_features(row)
    require(row['role']=='fit','teacher guidance is acquired for Fit only')
    paired=matches(row);comparisons=[]
    from .contracts import LABELS
    for c,ref in enumerate(row['references']):
        for q in range(4):
            comparisons.append(dict(index=4*c+q,reference_disease=LABELS[c],
                query_sha256=row['image_sha256'],query_box=list(BOXES[q]),
                reference_sha256=ref['image_sha256'],reference_box=list(BOXES[paired[c][q]])))
    task=dict(schema_version=1,teacher=teacher,teacher_sha256=teacher_sha256,prompt=PROMPT,
        pixel_space='prepared-280-RGB; 20x20 DINO patches; quadrant pooling',comparisons=comparisons)
    return dict(task,request_sha256=digest(task))


def parse_teacher(raw_text,task):
    """Invalid text is retained and masked, never repaired/retried here."""
    require(type(raw_text) is str and len(raw_text.encode())<=32768,'bounded raw teacher text required')
    target=dict(values=np.zeros((12,3)).tolist(),mask=np.zeros((12,3),dtype=bool).tolist())
    status='invalid'
    try:
        def unique(pairs):
            out={}
            for key,value in pairs:
                require(key not in out,'duplicate target key');out[key]=value
            return out
        value=json.loads(raw_text,object_pairs_hook=unique)
        require(type(value) is dict and set(value)=={'request_sha256','values'},'teacher response fields differ')
        require(value['request_sha256']==task['request_sha256'],'teacher request binding differs')
        values=value['values'];require(type(values) is list and len(values)==12,'target rows differ')
        for i,row in enumerate(values):
            require(type(row) is list and len(row)==3,'target columns differ')
            for j,x in enumerate(row):
                if x is None:continue
                require(type(x) in (int,float) and np.isfinite(x) and 0<=x<=1,'invalid target')
                target['values'][i][j]=x;target['mask'][i][j]=True
        status='valid' if np.asarray(target['mask']).any() else 'no_valid_targets'
    except (ValueError,TypeError,KeyError):
        target=dict(values=np.zeros((12,3)).tolist(),mask=np.zeros((12,3),dtype=bool).tolist())
    return target,dict(status=status,request_sha256=task['request_sha256'],raw_text=raw_text,
        raw_text_sha256=__import__('hashlib').sha256(raw_text.encode()).hexdigest())
