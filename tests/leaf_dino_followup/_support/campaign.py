import hashlib

from experiments.leaf_dino_followup import protocol
from experiments.leaf_refinement.assets import digest, json_bytes


def source():
    records=[]
    for fold in range(3):
        for dataset in ('plantvillage','plantseg'):
            for label in protocol.LABELS:
                key=f'{dataset}-{label}-{fold}'
                records.append(dict(image_id=key,dataset_id=dataset,label_id=label,group_id=key,
                    image_sha256=digest(key),split='train',fold=fold))
    return dict(schema_version=1,synthetic=True,labels=list(protocol.LABELS),records=records,
        source_manifest_sha256='a'*64,fold_map_sha256=digest({r['image_id']:r['fold'] for r in records}))


def write_fit(root,c,job):
    directory=root/'jobs'/job['id'];directory.mkdir()
    rows=sorted(c['authority']['records'],key=lambda r:r['image_id'])
    fitting=[r for r in rows if job['stage']=='final' or r['fold']!=job['fold']]
    held=[] if job['stage']=='final' else [r for r in rows if r['fold']==job['fold']]
    files={'adapted.pt':b'generated-not-a-checkpoint','admission.json':(root/'inputs/admission.json').read_bytes()}
    if job['stage']=='fold':
        predictions=[dict(r,arm=job['arm'],base_seed=job['base_seed'],actual_seed=job['actual_seed'],
            labels=list(protocol.LABELS),status='valid',predicted_label=r['label_id'],
            probabilities=[float(x==r['label_id']) for x in protocol.LABELS]) for r in held]
        files['held_predictions.jsonl']=b''.join(json_bytes(r)+b'\n' for r in predictions)
    for name,raw in files.items():(directory/name).write_bytes(raw)
    import math
    from experiments.leaf_refinement.runtime import PREPROCESS_IDENTITY
    receipt=dict(schema_version=1,method='leaf_dino_followup_v1',job_id=job['id'],stage=job['stage'],
        arm=job['arm'],base_seed=job['base_seed'],actual_seed=job['actual_seed'],fold=job['fold'],
        epochs=50,optimizer_steps=50*math.ceil(len(fitting)/12),labels=list(protocol.LABELS),
        engineering=True,recipe=protocol.RECIPE,authority_sha256=digest(c['authority']),
        fit_image_ids=[r['image_id'] for r in fitting],held_image_ids=[r['image_id'] for r in held],
        fit_items_sha256=digest([{k:r[k] for k in protocol.FIELDS} for r in fitting]),
        held_items_sha256=digest([{k:r[k] for k in protocol.FIELDS} for r in held]),
        encoder_identity=c['encoder_identity'],admission_sha256=c['config']['admission_sha256'],
        preprocess_identity=PREPROCESS_IDENTITY,producer_sha256=c['trainer_hashes'],device='cpu',
        trainable_encoder_names=['norm.weight'],initialization_sha256=digest(job['actual_seed']),
        batch_schedule_sha256=digest(job['actual_seed']),anchor_sha256='e'*64,frozen_prefix_sha256='f'*64,
        training_losses=[1.]*50,complete=True,adapted_bytes=len(files['adapted.pt']),
        outputs={name:hashlib.sha256(raw).hexdigest() for name,raw in files.items()})
    (directory/'receipt.json').write_bytes(json_bytes(receipt))
