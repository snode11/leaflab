import hashlib
import json
from pathlib import Path

LABELS=['early_blight','late_blight','leaf_mold']
METHOD='relative_leaf_evidence_v1'


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def sha(value):
    return hashlib.sha256(value).hexdigest()


def save(path,value):
    path.write_bytes(canonical(value)+b'\n')


def fixture(tmp_path,condition='attention',wrong=()):
    tmp_path.mkdir(exist_ok=True)
    images=tmp_path/'images'; images.mkdir(exist_ok=True)
    items=[]
    for source in ('plantseg','plantvillage'):
        for i,label in enumerate(LABELS):
            image_id=f'{source}-{i}'; (images/(image_id+'.jpg')).write_bytes(b'not decoded')
            items.append(dict(image_id=image_id,dataset_id=source,group_id=image_id,
                image_path=image_id+'.jpg',image_sha256=sha(image_id.encode()),split='validation',
                label_id=label,eligibility='leaf'))
    manifest=dict(schema_version=1,synthetic=True,workflow='automatic_leaf_whole_image_v1',
        input_kind='whole_image',labels=LABELS,image_root=str(images),source_cohort='generated',
        source_cohort_sha256='a'*64,items=items)
    path=tmp_path/'validation.json'; save(path,manifest)
    config=dict(condition=condition,epochs=10,batch_size=16,image_size=448,learning_rate=.001,
        weight_decay=.0001,threads=2,seed=20260923,device='cpu')
    checkpoint=sha(condition.encode()); rows=[]
    for i,item in enumerate(items):
        label=LABELS[(LABELS.index(item['label_id'])+(i in wrong))%3]
        rows.append(dict(schema_version=1,method_id=METHOD,condition=condition,synthetic=True,
            **{k:item[k] for k in ('image_id','dataset_id','group_id','image_sha256','split')},
            labels=LABELS,checkpoint_sha256=checkpoint,status='valid',predicted_label=label,
            probabilities=[.8 if x==label else .1 for x in LABELS]))
    predictions=tmp_path/(condition+'.jsonl')
    binding=dict(schema_version=1,method_id=METHOD,condition=condition,synthetic=True,
        checkpoint_sha256=checkpoint,manifest_sha256=sha(path.read_bytes()),training_manifest_sha256='b'*64,
        labels=LABELS,seed=20260923,config=config,code_sha256s={'relative.py':'c'*64},
        encoder_sha256=None,validation_items_sha256=sha(canonical(items)))
    publish(predictions,rows,binding)
    return path,predictions,manifest,rows,binding


def publish(path,rows,binding):
    raw=b''.join(canonical(r)+b'\n' for r in rows); path.write_bytes(raw)
    save(Path(str(path)+'.binding.json'),dict(binding,output_sha256=sha(raw)))
