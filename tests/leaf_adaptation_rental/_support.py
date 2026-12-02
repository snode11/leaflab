import copy
import importlib

import pytest


def api():
    try: return importlib.import_module('experiments.leaf_adaptation_rental.profile')
    except ModuleNotFoundError: pytest.fail('bounded profile not implemented')


def fixture(tmp_path):
    from experiments.leaf_refinement.assets import digest
    records=[]
    for f in range(3):
        for source in ('plantvillage','plantseg'):
            for label in ('early_blight','late_blight','leaf_mold'):
                uid=f'{f}-{source}-{label}'
                records.append(dict(image_id=uid,dataset_id=source,label_id=label,group_id=uid,
                    image_sha256=digest(uid),split='train',fold=f,image_path=uid+'.png'))
    authority=dict(schema_version=1,synthetic=True,records=records,labels=['early_blight','late_blight','leaf_mold'],
        source_manifest_sha256='a'*64,fold_map_sha256=digest({r['image_id']:r['fold'] for r in records}))
    resource=dict(started_at=1000,deadline=21000,max_campaign_seconds=20000,fit_seconds=1000,
        evaluation_seconds=300,preservation_seconds=120,cumulative_ceiling='300',observed_spend='34',
        outstanding='20',reserve='120',hourly_rate='1',storage_transfer='0')
    config=dict(execution_authorized=True,device='cuda',resource=resource,image_root=str(tmp_path),
        admission_path=str(tmp_path/'admission.json'),producer_sha256='c'*64,output_root=str(tmp_path/'campaign'))
    return dict(authority=authority,config=config,config_sha256='b'*64,
        encoder_identity={'generated':True},preprocess_identity={'generated':True})


def arm_result():
    return dict(seed=20260926,initialization_sha256='1'*64,anchor_sha256='2'*64,frozen_prefix_sha256='3'*64,
        losses=[1.,.9,.8,.7],step_seconds=[.1,.2,.15],initialization_seconds=1.,
        peak_allocated_bytes=100,peak_reserved_bytes=200,free_before_bytes=1000,free_after_bytes=800,total_bytes=1200)


def seams(monkeypatch,p):
    mod=api(); calls=[]
    monkeypatch.setattr(mod,'preflight',lambda *a,**k:copy.deepcopy(p))
    monkeypatch.setattr(mod.time,'time',lambda:1100.)
    def fake(prepared,batch,arm,deadline):
        calls.append((arm,[r['image_id'] for r in batch])); return arm_result()
    monkeypatch.setattr(mod,'_profile_arm',fake)
    monkeypatch.setattr(mod,'_gpu_info',lambda:dict(name='generated-fake',torch='test',cuda='test'))
    monkeypatch.setattr(mod,'_read_batch',lambda batch,root:(None,.1))
    return mod,calls
