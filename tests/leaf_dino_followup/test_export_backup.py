"""Generated archive corruption and portable provenance, never real transfer."""
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import tarfile

import pytest
from experiments.leaf_refinement.assets import json_bytes


@pytest.fixture(scope='module')
def archive_fixture(tmp_path_factory):
    path=Path(__file__).with_name('test_runtime.py')
    spec=importlib.util.spec_from_file_location('followup_archive_fixture',path)
    helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
    root=tmp_path_factory.mktemp('generated-followup-archive');p,_,_=helper.run(root)
    from experiments.leaf_dino_followup.export import export_campaign
    archive=root/'selected.tar.gz';run=Path(p['config']['output_root'])
    receipt=export_campaign(run,archive)
    with tarfile.open(archive) as stream:members={m.name:stream.extractfile(m).read() for m in stream}
    return members,receipt


def repack(tmp_path,members,receipt):
    archive=tmp_path/'archive.tar.gz'
    with tarfile.open(archive,'w:gz') as stream:
        for name,raw in members.items():
            info=tarfile.TarInfo(name);info.size=len(raw);stream.addfile(info,io.BytesIO(raw))
    sha=hashlib.sha256(archive.read_bytes()).hexdigest();receipt=copy.deepcopy(receipt);receipt['sha256']=sha
    r=tmp_path/'receipt.json';r.write_bytes(json_bytes(receipt))
    c=tmp_path/'completion.json';c.write_bytes(members['complete.json'])
    return archive,r,c,sha


@pytest.mark.parametrize('bad',['outer','missing','extra','checkpoint','seal','evaluation','cpu','preserved','seed','truth','malformed'])
def test_changed_selected_archive_refuses(archive_fixture,tmp_path,bad):
    from experiments.leaf_dino_followup.backup import verify_backup
    members,receipt=archive_fixture;members=copy.deepcopy(members)
    if bad=='missing':members.pop('jobs/final-20260926-B/adapted.pt')
    if bad=='extra':members['base-weights.pt']=b'forbidden'
    if bad=='checkpoint':members['jobs/final-20260926-B/adapted.pt']=b'changed'
    if bad=='malformed':members['complete.json']=b'{'
    if bad in ('seed','truth'):
        prefix='jobs/fold-20261026-0-B/'
        receipt_name=prefix+'receipt.json';value=json.loads(members[receipt_name])
        if bad=='seed':value['actual_seed']=20261126
        else:
            name=prefix+'held_predictions.jsonl';rows=[json.loads(line) for line in members[name].splitlines()]
            rows[0]['label_id']='leaf_mold' if rows[0]['label_id']!='leaf_mold' else 'early_blight'
            members[name]=b''.join(json_bytes(r)+b'\n' for r in rows)
            value['outputs']['held_predictions.jsonl']=hashlib.sha256(members[name]).hexdigest()
        members[receipt_name]=json_bytes(value)
        complete=json.loads(members['complete.json'])
        for n in complete['outputs']:complete['outputs'][n]=hashlib.sha256(members[n]).hexdigest()
        members['complete.json']=json_bytes(complete)
    if bad in ('seal','evaluation','cpu','preserved'):
        name={'seal':'final_seal.json','evaluation':'evaluation.json','cpu':'cpu.json','preserved':'inputs/prepared.json'}[bad]
        value=json.loads(members[name])
        if bad=='seal':value['comparison_sha256']='0'*64
        if bad=='evaluation':value['source']['automatic_promotion']=True
        if bad=='cpu':value['panel_image_ids'].reverse()
        if bad=='preserved':value['authority']['source_manifest_sha256']='0'*64
        members[name]=json_bytes(value)
        complete=json.loads(members['complete.json'])
        complete['outputs'][name]=hashlib.sha256(members[name]).hexdigest()
        if bad=='preserved':complete['provenance_sha256s'][name]=complete['outputs'][name]
        members['complete.json']=json_bytes(complete)
    paths=repack(tmp_path,members,receipt)
    with pytest.raises(ValueError):verify_backup(*paths[:3],expected_sha256='0'*64 if bad=='outer' else paths[3])


def test_backup_never_reopens_historical_absolute_inputs(archive_fixture,tmp_path,monkeypatch):
    from experiments.leaf_dino_followup import backup,profile
    members,receipt=archive_fixture;paths=repack(tmp_path,members,receipt)
    read=profile.read_bytes
    admission=json.loads(members['inputs/config.json'])['admission_path']
    def guard(path,*a,**k):
        assert str(path)!=admission,'archived original host path reopened'
        return read(path,*a,**k)
    monkeypatch.setattr(profile,'read_bytes',guard)
    assert backup.verify_backup(*paths[:3],expected_sha256=paths[3])['verified']


def test_incoming_headroom_is_preserved(tmp_path,monkeypatch):
    from experiments.leaf_dino_followup.backup import check_incoming_space
    monkeypatch.setattr(shutil,'disk_usage',lambda p:type('Space',(),{'free':15*2**30+50})())
    with pytest.raises(ValueError):check_incoming_space(tmp_path,51)
    assert check_incoming_space(tmp_path,50)['headroom_after_bytes']==15*2**30


def test_duplicate_archive_member_refuses(archive_fixture,tmp_path):
    from experiments.leaf_dino_followup.backup import verify_backup
    members,receipt=archive_fixture;archive,r,c,_=repack(tmp_path,members,receipt)
    with tarfile.open(archive,'w:gz') as stream:
        for name,raw in [*members.items(),next(iter(members.items()))]:
            info=tarfile.TarInfo(name);info.size=len(raw);stream.addfile(info,io.BytesIO(raw))
    sha=hashlib.sha256(archive.read_bytes()).hexdigest();value=json.loads(r.read_bytes());value['sha256']=sha;r.write_bytes(json_bytes(value))
    with pytest.raises(ValueError):verify_backup(archive,r,c,expected_sha256=sha)
