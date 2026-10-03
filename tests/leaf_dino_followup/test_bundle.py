"""No-copy packaging and bounded historical metadata staging."""
import hashlib
import importlib
import io
import json
import tarfile

import pytest


def api():
    spec = importlib.util.find_spec('experiments.leaf_dino_followup.bundle')
    assert spec is not None, 'follow-up bundle implementation missing'
    return importlib.import_module(spec.name)


def test_stage_history_selects_only_pinned_small_files(tmp_path, monkeypatch):
    m = api(); archive = tmp_path/'selected.tar.gz'; raw = b'{"n":1}\n'
    pins = {'jobs/fold-0-B/receipt.json':hashlib.sha256(raw).hexdigest()}
    with tarfile.open(archive, 'w:gz') as tf:
        for name, data in [(next(iter(pins)),raw), ('jobs/fold-0-B/adapted.pt',b'large-not-selected')]:
            member = tarfile.TarInfo(name); member.size = len(data)
            tf.addfile(member, io.BytesIO(data))
    verification = tmp_path/'backup_verification.json'
    verification.write_text(json.dumps(dict(verified=True,archive_sha256='a'*64,member_sha256=pins)))
    monkeypatch.setattr(m, 'HISTORY_PINS', pins)
    monkeypatch.setattr(m, 'PRIOR_ARCHIVE_SHA256', 'a'*64)
    result = m.stage_history(archive, verification, tmp_path/'history')
    assert result['materialized_bytes'] == len(raw)
    assert not (tmp_path/'history/jobs/fold-0-B/adapted.pt').exists()
    assert (tmp_path/'history'/next(iter(pins))).read_bytes() == raw
    with pytest.raises(ValueError, match='fresh'):
        m.stage_history(archive, verification, tmp_path/'history')


def test_stage_history_refuses_corrupt_selected_bytes_before_writes(tmp_path, monkeypatch):
    m = api(); archive = tmp_path/'selected.tar.gz'; name='receipt.json'
    pins = {name:'b'*64}
    with tarfile.open(archive,'w:gz') as tf:
        member=tarfile.TarInfo(name);member.size=2;tf.addfile(member,io.BytesIO(b'{}'))
    verification=tmp_path/'v.json'
    verification.write_text(json.dumps(dict(verified=True,archive_sha256='a'*64,member_sha256=pins)))
    monkeypatch.setattr(m,'HISTORY_PINS',pins);monkeypatch.setattr(m,'PRIOR_ARCHIVE_SHA256','a'*64)
    with pytest.raises(ValueError,match='identity'):
        m.stage_history(archive,verification,tmp_path/'history')
    assert not (tmp_path/'history').exists()


def test_manifest_references_files_without_copying_assets(tmp_path, monkeypatch):
    m=api(); p=tmp_path/'data.bin';p.write_bytes(b'canonical')
    monkeypatch.setattr(m,'payload_pins',lambda root:{'data.bin':hashlib.sha256(p.read_bytes()).hexdigest()})
    result=m.build_manifest(tmp_path,tmp_path/'kit')
    assert result['total_bytes']==9 and result['assets_copied'] is False
    assert not (tmp_path/'kit/data.bin').exists()
    assert json.loads((tmp_path/'kit/resource-input.template.json').read_text())['execution_authorized'] is False
    assert all(v is None for v in json.loads((tmp_path/'kit/resource-input.template.json').read_text())['resource'].values())
    assert m.verify_manifest(tmp_path,tmp_path/'kit/transfer_manifest.json',result['manifest_sha256'])['total_bytes']==9
    p.write_bytes(b'changed')
    with pytest.raises(ValueError):
        m.verify_manifest(tmp_path,tmp_path/'kit/transfer_manifest.json',result['manifest_sha256'])


def test_disabled_template_is_not_a_launch_configuration():
    m=api(); value=m.disabled_resource_template()
    assert value['execution_authorized'] is False
    assert all(value['resource'][k] is None for k in ('profile_seconds','prediction_seconds','cpu_seconds'))
    from experiments.leaf_dino_followup.runner import validate_config
    with pytest.raises(ValueError): validate_config(value,now=0)


@pytest.mark.parametrize('problem', ['missing', 'duplicate', 'link'])
def test_history_rejects_incomplete_or_nonregular_members(tmp_path, monkeypatch, problem):
    m=api(); raw=b'{}'; name='receipt.json'; archive=tmp_path/'a.tar.gz'
    pins={name:hashlib.sha256(raw).hexdigest()}
    monkeypatch.setattr(m,'HISTORY_PINS',pins);monkeypatch.setattr(m,'PRIOR_ARCHIVE_SHA256','a'*64)
    with tarfile.open(archive,'w:gz') as tf:
        for _ in range(2 if problem=='duplicate' else int(problem!='missing')):
            member=tarfile.TarInfo(name);member.size=len(raw)
            if problem=='link': member.type=tarfile.SYMTYPE;member.linkname='outside';member.size=0
            tf.addfile(member,io.BytesIO(raw) if member.isfile() else None)
    v=tmp_path/'verification.json';v.write_text(json.dumps(dict(verified=True,archive_sha256='a'*64,member_sha256=pins)))
    with pytest.raises(ValueError):m.stage_history(archive,v,tmp_path/'history')
    assert not (tmp_path/'history').exists()


def config_fixture(tmp_path, monkeypatch):
    m=api()
    from experiments.leaf_dino_followup import campaign
    # Generated locator/resource graph: no image, weight, prepared-data or GPU read.
    admission=tmp_path/m.original.ADMISSION;admission.parent.mkdir(parents=True)
    admission.write_text(json.dumps(dict(source_root='/old/source',weights_path='/old/weights',identity='preserved')))
    history=tmp_path/m.HISTORY_ROOT/'history_inventory.json';history.parent.mkdir(parents=True);history.write_text('{}')
    pins={str(p.relative_to(tmp_path)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (admission,history)}
    monkeypatch.setattr(m,'payload_pins',lambda root:pins)
    monkeypatch.setattr(campaign,'code_hashes',lambda:{'generated.py':'a'*64})
    monkeypatch.setattr(m.time,'time',lambda:1000)
    resource=dict(started_at=1000,deadline=10000,max_campaign_seconds=9000,preservation_seconds=100,
        fit_seconds=100,profile_seconds=100,prediction_seconds=50,cpu_seconds=100,evaluation_seconds=100,
        cumulative_ceiling='300',observed_spend='20',outstanding='0',reserve='120',hourly_rate='1',storage_transfer='1')
    info=m.build_manifest(tmp_path,tmp_path/'kit')
    return m,info,resource


def test_configure_translates_only_locators_and_retains_disabled_authority(tmp_path,monkeypatch):
    m,info,resource=config_fixture(tmp_path,monkeypatch)
    incoming=tmp_path/'resource.json';incoming.write_text(json.dumps(dict(execution_authorized=False,resource=resource)))
    result=m.configure(tmp_path,tmp_path/'kit/transfer_manifest.json',info['manifest_sha256'],tmp_path/'deployment',incoming)
    config=json.loads((tmp_path/'deployment/config.json').read_text())
    admission=json.loads((tmp_path/'deployment/admission.json').read_text())
    assert config['resource']==resource and config['execution_authorized'] is False
    assert admission==dict(source_root=str(tmp_path/m.original.ASSET_ROOT/'source'),
        weights_path=str(tmp_path/m.original.ASSET_ROOT/'dinov2_vits14_pretrain.pth'),identity='preserved')
    assert hashlib.sha256((tmp_path/'deployment/config.json').read_bytes()).hexdigest()==result['config_sha256']
    assert not (tmp_path/'deployment/results').exists()
    with pytest.raises(ValueError,match='fresh'):
        m.configure(tmp_path,tmp_path/'kit/transfer_manifest.json',info['manifest_sha256'],tmp_path/'deployment',incoming)


@pytest.mark.parametrize('problem',['authorization','missing_bound','expired','extra'])
def test_configure_refuses_unsafe_inputs_before_any_write(tmp_path,monkeypatch,problem):
    m,info,resource=config_fixture(tmp_path,monkeypatch)
    value=dict(execution_authorized=False,resource=resource)
    if problem=='authorization':value['execution_authorized']=True
    if problem=='missing_bound':resource['fit_seconds']=None
    if problem=='expired':monkeypatch.setattr(m.time,'time',lambda:11000)
    if problem=='extra':value['retry']=True
    incoming=tmp_path/'resource.json';incoming.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        m.configure(tmp_path,tmp_path/'kit/transfer_manifest.json',info['manifest_sha256'],tmp_path/'deployment',incoming)
    assert not (tmp_path/'deployment').exists()
