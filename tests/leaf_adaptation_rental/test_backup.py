"""Tiny generated selected archives, never real weights/images/transfers."""
import hashlib
import importlib
import importlib.util
import io
import json
from pathlib import Path
import tarfile

import pytest

from experiments.leaf_refinement.assets import digest, json_bytes


def api():
    return importlib.import_module('experiments.leaf_adaptation_rental.backup')


def helper():
    path = Path(__file__).parents[1]/'leaf_adaptation/test_campaign.py'
    spec = importlib.util.spec_from_file_location('backup_fixture_campaign', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def generated(tmp_path):
    from experiments.leaf_adaptation import campaign, export
    from experiments.leaf_adaptation.evaluate import evaluate
    from experiments.leaf_refinement.evaluate import prepare_incumbent
    h = helper()
    population = h.population()
    records = population['records']
    raw = {'inputs/source.json': json_bytes(dict(schema_version=1, synthetic=True,
        labels=population['labels'], items=[{k:v for k,v in r.items() if k != 'fold'} for r in records]))}
    for fold in range(3):
        prefix = f'results/cross_source/fold-{fold}/'
        rows = [dict(r, arm='cross_source', synthetic=True) for r in h.predictions(population) if r['fold']==fold]
        raw[prefix+'held_predictions.jsonl'] = b''.join(json_bytes(r)+b'\n' for r in rows)
        raw[prefix+'receipt.json'] = json_bytes(dict(complete=True, arm='cross_source', fold=fold,
            source_manifest_sha256=hashlib.sha256(raw['inputs/source.json']).hexdigest(),
            config={'seed':20260926}, model_seed=20260926+fold,
            held_image_ids=[r['image_id'] for r in rows],
            fit_image_ids=[r['image_id'] for r in records if r['fold']!=fold],
            code_sha256s={'generated.py':'a'*64}, outputs={'held_predictions.jsonl':hashlib.sha256(raw[prefix+'held_predictions.jsonl']).hexdigest()}))
    inventory={name:hashlib.sha256(b).hexdigest() for name,b in raw.items()}
    admitted=prepare_incumbent(raw,expected_member_hashes=inventory)
    prepared_root=tmp_path/'prepared';prepared_root.mkdir()
    for name,b in raw.items():
        p=prepared_root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
    (prepared_root/'incumbent_inventory.json').write_bytes(json_bytes(inventory))
    c=h.config(tmp_path);c['execution_authorized']=True
    c['inventory_sha256']=digest(inventory)
    admission=dict(schema_version=1,architecture='dinov2_vits14',source_revision=campaign.SOURCE_REVISION,
        source_files={},weights_sha256=campaign.ENCODER_SHA256,weights_bytes=campaign.ENCODER_BYTES,
        license='Apache-2.0',source_root=str(tmp_path/'author'),weights_path=str(tmp_path/'weights'))
    (tmp_path/'admission.json').write_bytes(json_bytes(admission));c['admission_sha256']=digest(admission)
    (tmp_path/'images').mkdir();c['producer_sha256']=digest(campaign.code_hashes())
    config_path=tmp_path/'config.json';config_path.write_bytes(json_bytes(c))
    context=campaign.preflight(config_path,digest(c),now=1000)
    assert context['authority']==admitted['authority']
    root=Path(c['output_root']);root.mkdir()
    pins=campaign._save_provenance(root,context)
    streams={'B':[],'R':[]}
    for job in campaign.JOBS:
        fold,arm=job;p=root/f'jobs/fold-{fold}-{arm}';p.parent.mkdir(exist_ok=True)
        h.stub(job,p,context)
        streams[arm].extend(json.loads(line) for line in (p/'held_predictions.jsonl').read_bytes().splitlines())
    (root/'evaluation.json').write_bytes(json_bytes(evaluate(context['authority'],streams,incumbent=context['incumbent']['rows'])))
    outputs=dict(pins)
    for p in root.rglob('*'):
        if p.is_file():outputs[str(p.relative_to(root))]=hashlib.sha256(p.read_bytes()).hexdigest()
    completion=dict(schema_version=1,complete=True,engineering=True,automatic_promotion=False,
        config_sha256=digest(c),provenance_sha256s=pins,outputs=outputs)
    (root/'complete.json').write_bytes(json_bytes(completion))
    archive=tmp_path/'selected.tar.gz';receipt=export.export_campaign(root,archive)
    receipt_path=tmp_path/'export_receipt.json';receipt_path.write_bytes(json_bytes(receipt))
    return archive,receipt_path,root/'complete.json',receipt['sha256']


def repack(paths, change):
    archive,receipt,completion,_=paths
    with tarfile.open(archive) as t:
        members=[(m,t.extractfile(m).read()) for m in t]
    members=change(members)
    with tarfile.open(archive,'w:gz') as t:
        for m,b in members:t.addfile(m,io.BytesIO(b) if m.isfile() else None)
    sha=hashlib.sha256(archive.read_bytes()).hexdigest()
    r=json.loads(receipt.read_bytes());r['sha256']=sha;receipt.write_bytes(json_bytes(r))
    return archive,receipt,completion,sha


def test_real_export_shape_verifies_without_extraction_or_models(tmp_path,monkeypatch):
    paths=generated(tmp_path)
    monkeypatch.setattr(tarfile.TarFile,'extractall',lambda *a,**k:pytest.fail('no extraction'))
    monkeypatch.setattr(tarfile.TarFile,'extract',lambda *a,**k:pytest.fail('no extraction'))
    before={str(p) for p in tmp_path.rglob('*')}
    result=api().verify_backup(*paths[:3],expected_sha256=paths[3])
    assert result['verified'] is True and result['checkpoints']==result['held_streams']==6
    assert result['engineering'] is True and result['models_loaded'] is False
    assert result['archive_sha256']==paths[3] and result['full_extraction'] is False
    assert before=={str(p) for p in tmp_path.rglob('*')}


@pytest.mark.parametrize('change',['outer','bytes','missing','extra','duplicate','traversal','symlink','hardlink','completion','receipt'])
def test_bad_backup_refuses(tmp_path,change):
    paths=generated(tmp_path)
    if change=='outer':paths=(*paths[:3],'0'*64)
    elif change=='completion':
        c=json.loads(paths[2].read_bytes());c['automatic_promotion']=True;paths[2].write_bytes(json_bytes(c))
    elif change=='receipt':
        c=json.loads(paths[1].read_bytes());c['members'].pop();paths[1].write_bytes(json_bytes(c))
    else:
        def mutate(ms):
            if change=='missing':return [(m,b) for m,b in ms if m.name!='jobs/fold-0-B/adapted.pt']
            if change=='bytes':
                m,b=next(x for x in ms if x[0].name.endswith('adapted.pt'));return [(x,b'X'*len(y) if x is m else y) for x,y in ms]
            if change=='duplicate':return ms+[ms[0]]
            m=tarfile.TarInfo('../escape' if change=='traversal' else 'extra.txt')
            if change in ('symlink','hardlink'):
                m.type=tarfile.SYMTYPE if change=='symlink' else tarfile.LNKTYPE;m.linkname='complete.json'
            return ms+[(m,b'')]
        paths=repack(paths,mutate)
    with pytest.raises(ValueError):api().verify_backup(*paths[:3],expected_sha256=paths[3])


def test_free_space_guard_before_incoming_copy(tmp_path,monkeypatch):
    m=api()
    monkeypatch.setattr(m.shutil,'disk_usage',lambda p: type('Space',(),{'free':15*2**30+99})())
    with pytest.raises(ValueError):m.check_incoming_space(tmp_path,100)
    assert m.check_incoming_space(tmp_path,99)['headroom_after_bytes']==15*2**30
    with pytest.raises(ValueError):m.check_incoming_space(tmp_path,True)


def test_cli_fresh_small_record_and_no_overwrite(tmp_path,capsys):
    paths=generated(tmp_path);output=tmp_path/'verification.json'
    args=['verify','--archive',str(paths[0]),'--receipt',str(paths[1]),'--completion',str(paths[2]),
          '--expected-sha256',paths[3],'--output',str(output)]
    assert api().main(args)==0
    original=output.read_bytes();assert json.loads(original)['verified'] is True
    assert api().main(args)!=0 and output.read_bytes()==original


@pytest.mark.parametrize('target', ['fit_seed','paired_initialization','held_truth','evaluation',
                                   'prepared','admission','producer','environment'])
def test_rehashed_outer_and_completion_do_not_bypass_relationships(tmp_path,target):
    paths=generated(tmp_path)
    def mutate(members):
        contents={m.name:b for m,b in members}
        if target in ('fit_seed','paired_initialization'):
            name='jobs/fold-0-R/receipt.json';value=json.loads(contents[name])
            value['actual_seed' if target=='fit_seed' else 'initialization_sha256']=0 if target=='fit_seed' else '0'*64
        elif target=='held_truth':
            name='jobs/fold-0-R/held_predictions.jsonl'
            rows=[json.loads(line) for line in contents[name].splitlines()];rows[0]['label_id']='leaf_mold'
            contents[name]=b''.join(json_bytes(r)+b'\n' for r in rows)
            name='jobs/fold-0-R/receipt.json';value=json.loads(contents[name])
            value['outputs']['held_predictions.jsonl']=hashlib.sha256(contents['jobs/fold-0-R/held_predictions.jsonl']).hexdigest()
        elif target=='evaluation':
            name='evaluation.json';value=json.loads(contents[name]);value['automatic_promotion']=True
        elif target=='prepared':
            name='inputs/prepared.json';value=json.loads(contents[name]);value['authority']['source_manifest_sha256']='0'*64
        elif target=='admission':
            name='inputs/admission.json';value=json.loads(contents[name]);value['weights_sha256']='0'*64
        elif target=='producer':
            name='producer/experiments/leaf_adaptation/protocol.py';contents[name]+=b'\n# changed\n';value=None
        else:
            name='inputs/environment.json';value={'python':'fake'}
        if value is not None:contents[name]=json_bytes(value)
        complete=json.loads(contents['complete.json'])
        for key in complete['outputs']:
            complete['outputs'][key]=hashlib.sha256(contents[key]).hexdigest()
        # Rebase the captured map too; independent config/inventory/producer or
        # reconstructed authority must still reject the altered semantics.
        for key in complete['provenance_sha256s']:
            complete['provenance_sha256s'][key]=complete['outputs'][key]
        contents['complete.json']=json_bytes(complete);paths[2].write_bytes(contents['complete.json'])
        for member,_ in members:member.size=len(contents[member.name])
        return [(m,contents[m.name]) for m,_ in members]
    paths=repack(paths,mutate)
    with pytest.raises(ValueError):api().verify_backup(*paths[:3],expected_sha256=paths[3])


def test_archive_symlink_refuses(tmp_path):
    paths=generated(tmp_path);link=tmp_path/'linked.tar.gz';link.symlink_to(paths[0])
    with pytest.raises(ValueError):api().verify_backup(link,*paths[1:3],expected_sha256=paths[3])


def test_no_optional_runtime_and_checkpoint_bytes_not_retained(tmp_path,monkeypatch):
    import builtins
    paths=generated(tmp_path);module=api();original=builtins.__import__
    def guarded(name,*args,**kwargs):
        if name.split('.')[0] in ('torch','torchvision','PIL','numpy','transformers','socket'):
            pytest.fail('verification imported optional model/network runtime')
        return original(name,*args,**kwargs)
    monkeypatch.setattr(builtins,'__import__',guarded)
    assert module.verify_backup(*paths[:3],expected_sha256=paths[3])['models_loaded'] is False
    names=set(json.loads(paths[1].read_bytes())['members'])
    metadata,hashes,sizes,_=module._stream_archive(paths[0],paths[3],names)
    assert sum(n.endswith('/adapted.pt') for n in hashes)==6
    assert all(not n.endswith('/adapted.pt') for n in metadata)
    assert all(sizes[n]>0 for n in hashes if n.endswith('/adapted.pt'))
