"""Generated metadata only; no archived records, pixels or model operations."""
import copy
import hashlib
import importlib
import json
import math

import pytest

from experiments.leaf_adaptation.protocol import LABELS, RECIPE, FIELDS
from experiments.leaf_refinement.assets import digest, json_bytes


def module():
    return importlib.import_module('experiments.leaf_dino_followup.protocol')


def source_fixture():
    records = []
    for source in ('plantvillage', 'plantseg'):
        for label in LABELS:
            for fold in range(3):
                for group, size in enumerate((1, 3)):
                    for image in range(size):
                        key = f'{source}-{label}-{fold}-{group}-{image}'
                        records.append(dict(image_id=key, dataset_id=source, label_id=label,
                            group_id=f'{source}-{label}-{fold}-{group}', fold=fold,
                            split='train', image_sha256=hashlib.sha256(key.encode()).hexdigest(),
                            image_path=key+'.png', eligibility='leaf'))
    records.sort(key=lambda r: r['image_id'])
    return dict(schema_version=1, synthetic=True, records=records, labels=list(LABELS),
        source_manifest_sha256='a'*64,
        fold_map_sha256=digest({r['image_id']: r['fold'] for r in records}))


def streams_fixture(authority):
    streams = {}
    for arm in ('B', 'R'):
        for seed in (20260926, 20261026, 20261126):
            rows = []
            for record in authority['records']:
                prediction = record['label_id']
                if arm == 'B' and record['group_id'].endswith('-0'):
                    prediction = LABELS[(LABELS.index(prediction)+1) % 3]
                rows.append(dict(record, arm=arm, base_seed=seed, actual_seed=seed+record['fold'],
                    labels=list(LABELS), status='valid', predicted_label=prediction,
                    probabilities=[float(x == prediction) for x in LABELS]))
            streams[f'{arm}-{seed}'] = rows
    return streams


def historical_fixture(authority, streams):
    members = {}
    for fold in range(3):
        for arm in ('B', 'R'):
            prefix = f'jobs/fold-{fold}-{arm}/'
            rows = [{k:v for k,v in r.items() if k not in ('arm','base_seed','actual_seed')}
                for r in streams[f'{arm}-20260926'] if r['fold'] == fold]
            raw = b''.join(json_bytes(r)+b'\n' for r in rows)
            fitting = [r for r in authority['records'] if r['fold'] != fold]
            held = [r for r in authority['records'] if r['fold'] == fold]
            receipt = dict(schema_version=1, method='leaf_dino_adaptation_v1', arm=arm,
                fold=fold, base_seed=20260926, actual_seed=20260926+fold, epochs=50,
                optimizer_steps=50*math.ceil(len(fitting)/12), labels=list(LABELS),
                engineering=True, recipe=copy.deepcopy(RECIPE), complete=True,
                authority_sha256=digest(authority), fit_image_ids=[r['image_id'] for r in fitting],
                held_image_ids=[r['image_id'] for r in held],
                fit_items_sha256=digest([{k:r[k] for k in FIELDS} for r in fitting]),
                held_items_sha256=digest([{k:r[k] for k in FIELDS} for r in held]),
                initialization_sha256='b'*64, batch_schedule_sha256='c'*64,
                anchor_sha256='d'*64, frozen_prefix_sha256='e'*64,
                encoder_identity={'fixture':'not-a-model'}, admission_sha256='f'*64,
                preprocess_identity={'fixture':'no-pixels'}, producer_sha256={'fixture.py':'a'*64},
                trainable_encoder_names=['blocks.8.fixture', 'norm.weight'], device='cpu',
                training_losses=[1.0]*50, adapted_bytes=123,
                outputs={'adapted.pt':'9'*64, 'held_predictions.jsonl':hashlib.sha256(raw).hexdigest()})
            members[prefix+'receipt.json'] = json_bytes(receipt)
            members[prefix+'held_predictions.jsonl'] = raw
    return members, {name:hashlib.sha256(raw).hexdigest() for name,raw in members.items()}


def test_exact_finite_job_order_and_fresh_values():
    p = module()
    assert callable(getattr(p, 'jobs', None)), 'missing followup jobs API'
    jobs = p.jobs()
    assert type(jobs) is tuple and len(jobs) == 24
    assert [j['stage'] for j in jobs] == ['fold']*12+['final']*6+['predict']*6
    assert jobs[0] == dict(id='fold-20261026-0-B',stage='fold',arm='B',base_seed=20261026,actual_seed=20261026,fold=0)
    assert jobs[-1] == dict(id='predict-20261126-R',stage='predict',arm='R',base_seed=20261126,actual_seed=20261126,fold=None)
    assert len({j['id'] for j in jobs}) == 24
    assert p.BASE_SEEDS == (20260926,20261026,20261126)
    assert len({base+fold for base in p.BASE_SEEDS for fold in range(3)}) == 9
    assert p.RECIPE == RECIPE
    jobs[0]['arm'] = 'forged'
    assert p.jobs()[0]['arm'] == 'B'


@pytest.mark.parametrize('field,value', [('fold',True),('base_seed',20260927),('actual_seed',0),('stage','cpu'),('id','bad')])
def test_job_forgery_refuses(field, value):
    p = module(); job = p.jobs()[0]; job[field] = value
    with pytest.raises(ValueError): p.validate_job(job)


def test_historical_reuse_authenticates_twelve_small_members_no_checkpoints():
    p = module(); authority = source_fixture(); streams = streams_fixture(authority)
    members, hashes = historical_fixture(authority, streams)
    original = copy.deepcopy(members)
    reused = p.prepare_historical(authority, members, expected_member_hashes=hashes)
    assert set(reused) == {'streams','historical_lineage'}
    assert set(reused['streams']) == {'B-20260926','R-20260926'}
    assert reused['historical_lineage']['checkpoint_bytes_reused'] is False
    assert reused['historical_lineage']['member_sha256s'] == hashes
    assert members == original
    assert len(reused['streams']['B-20260926']) == len(authority['records'])
    p.validate_historical_lineage(authority, reused['streams'], reused['historical_lineage'])


@pytest.mark.parametrize('fault', ['raw','missing','recipe','seed','held','paired','producer','checkpoint_copy'])
def test_historical_lineage_fails_closed(fault):
    p=module(); a=source_fixture(); s=streams_fixture(a); members, hashes=historical_fixture(a,s)
    path='jobs/fold-0-R/receipt.json'
    receipt=json.loads(members[path])
    if fault=='raw': members[path]+=b' '
    elif fault=='missing': del members[path]
    elif fault=='checkpoint_copy': members['jobs/fold-0-R/adapted.pt']=b'not allowed'
    else:
        if fault=='recipe': receipt['recipe']['epochs']=51
        if fault=='seed': receipt['actual_seed']=20260927
        if fault=='held': receipt['held_image_ids'].pop()
        if fault=='paired': receipt['initialization_sha256']='8'*64
        if fault=='producer': receipt['producer_sha256']={}
        members[path]=json_bytes(receipt); hashes[path]=hashlib.sha256(members[path]).hexdigest()
    with pytest.raises(ValueError): p.prepare_historical(a,members,expected_member_hashes=hashes)


def test_import_is_metadata_only():
    import subprocess, sys
    result=subprocess.run([sys.executable,'-c',
        "import sys; import experiments.leaf_dino_followup.protocol; "
        "assert not ({'torch','PIL','numpy','transformers'} & set(sys.modules))"],capture_output=True,text=True)
    assert result.returncode==0, result.stderr


def test_job_rejects_equal_but_nonbuiltin_string_identity():
    class ForgedString(str):
        pass
    p=module(); job=p.jobs()[0]; job['stage']=ForgedString('fold')
    with pytest.raises(ValueError): p.validate_job(job)
