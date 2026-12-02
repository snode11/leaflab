"""Generated metadata only; no archived records, pixels or model operations."""
import copy
import hashlib
import importlib
import json

import pytest

from experiments.leaf_adaptation.protocol import RECIPE
from experiments.leaf_refinement.assets import json_bytes

from tests.leaf_dino_followup._support.protocol import (
    historical_fixture,
    source_fixture,
    streams_fixture,
)


def module():
    return importlib.import_module('experiments.leaf_dino_followup.protocol')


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
