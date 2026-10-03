"""Generated states and records only; no tensor deserialization or pixels."""
import copy
import hashlib
import importlib
import json
from pathlib import Path

import pytest

from experiments.leaf_refinement.assets import digest,json_bytes
from experiments.leaf_dino_followup import protocol


def api():
    return importlib.import_module('experiments.leaf_dino_followup.campaign')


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


def context(tmp_path,monkeypatch):
    mod=api(); root=tmp_path/'run';(root/'inputs').mkdir(parents=True);(root/'jobs').mkdir()
    authority=source();comparison={'synthetic':True,'fixture':'comparison-metadata-only'}
    admission=dict(schema_version=1,architecture='dinov2_vits14',source_revision='r',
        source_files={},weights_sha256='b'*64,weights_bytes=88283115,license='Apache-2.0')
    raw=json_bytes(admission);(root/'inputs/admission.json').write_bytes(raw)
    config={'admission_sha256':hashlib.sha256(raw).hexdigest(),'device':'cpu','producer_sha256':digest({'fixture':'c'*64})}
    raw=json_bytes(config);(root/'inputs/config.json').write_bytes(raw)
    c=dict(config=config,config_sha256=hashlib.sha256(raw).hexdigest(),authority=authority,
        comparison=comparison,encoder_identity=dict(admission,implementation='author_vit_small_cpu_sdpa_v1'),
        trainer_hashes={'fixture':'d'*64})
    monkeypatch.setattr(mod,'code_hashes',lambda:{'fixture':'c'*64})
    monkeypatch.setattr(mod,'trainer_code_hashes',lambda:{'fixture':'d'*64})
    monkeypatch.setattr(mod,'load_inputs',lambda config:dict(authority=authority,comparison=comparison))
    return root,c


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


def test_six_finals_seal_before_any_prediction(tmp_path,monkeypatch):
    root,c=context(tmp_path,monkeypatch)
    finals=[j for j in protocol.jobs() if j['stage']=='final']
    for job in finals[:-1]:write_fit(root,c,job)
    with pytest.raises(ValueError):api().publish_final_seal(root,c)
    assert not (root/'final_seal.json').exists()
    write_fit(root,c,finals[-1]);seal=api().publish_final_seal(root,c)
    assert set(seal['finals'])=={j['id'] for j in finals}
    assert api().authenticate_final_seal(root/'final_seal.json',root/'jobs',c['authority'],
        c['comparison'],config_sha256=c['config_sha256'])==seal


@pytest.mark.parametrize('bad',['checkpoint','receipt','seed','pair','comparison','config','missing'])
def test_seal_and_final_identity_tamper_refuse(tmp_path,monkeypatch,bad):
    root,c=context(tmp_path,monkeypatch);finals=[j for j in protocol.jobs() if j['stage']=='final']
    for job in finals:write_fit(root,c,job)
    api().publish_final_seal(root,c)
    directory=root/'jobs'/finals[-1]['id']
    if bad=='checkpoint':(directory/'adapted.pt').write_bytes(b'changed')
    if bad=='receipt':(directory/'receipt.json').write_bytes(b'{}')
    if bad in ('seed','pair'):
        r=json.loads((directory/'receipt.json').read_bytes())
        r['actual_seed' if bad=='seed' else 'initialization_sha256']=123 if bad=='seed' else '0'*64
        (directory/'receipt.json').write_bytes(json_bytes(r))
    if bad=='comparison': c['comparison']={'changed':True}
    if bad=='config': (root/'inputs/config.json').write_text('{}')
    if bad=='missing': (directory/'adapted.pt').rename(directory/'preserved-old.pt')
    with pytest.raises(ValueError):api().authenticate_final_seal(root/'final_seal.json',root/'jobs',
        c['authority'],c['comparison'],config_sha256=c['config_sha256'])
