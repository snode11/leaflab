"""Stub workers test finite orchestration, not model quality or GPU feasibility."""
import copy
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import tarfile

import pytest

from experiments.leaf_refinement.assets import digest, json_bytes
from experiments.leaf_adaptation.protocol import BASE_SEED, FIELDS, LABELS, RECIPE

def _fixture_module(name):
    spec=importlib.util.spec_from_file_location(name,Path(__file__).with_name(name+'.py'))
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


population, predictions = (_fixture_module('test_admission').population,
                           _fixture_module('test_admission').predictions)
config = _fixture_module('test_runner').config


def api():
    return importlib.import_module('experiments.leaf_adaptation.campaign')


def setup(tmp_path, monkeypatch):
    module = api(); c = config(tmp_path)
    monkeypatch.setattr(module, 'trainer_code_hashes', lambda: {
        'experiments/leaf_adaptation/protocol.py': hashlib.sha256(
            (module.REPOSITORY/'experiments/leaf_adaptation/protocol.py').read_bytes()).hexdigest()})
    a = population()
    prepared = dict(authority=a, incumbent=dict(rows=predictions(a)), incumbent_identity={'fixture': True})
    (tmp_path/'images').mkdir(); (tmp_path/'prepared').mkdir()
    inventory={}
    for name in module.MEMBERS:
        path=tmp_path/'prepared'/name; path.parent.mkdir(parents=True,exist_ok=True)
        raw=json_bytes({'generated_member':name}); path.write_bytes(raw)
        inventory[name]=hashlib.sha256(raw).hexdigest()
    raw=json_bytes(inventory)
    (tmp_path/'prepared/incumbent_inventory.json').write_bytes(raw)
    c['inventory_sha256']=hashlib.sha256(raw).hexdigest()
    admission = dict(schema_version=1, architecture='dinov2_vits14',
        source_revision='7764ea0f912e53c92e82eb78a2a1631e92725fc8',
        weights_sha256='b938bf1bc15cd2ec0feacfe3a1bb553fe8ea9ca46a7e1d8d00217f29aef60cd9',
        weights_bytes=88283115, license='Apache-2.0', source_files={},
        source_root=str(tmp_path/'author'), weights_path=str(tmp_path/'weights.pt'))
    # No source code/weights/pixels are loaded during metadata-only check.
    p = tmp_path/'admission.json'; p.write_bytes(json_bytes(admission))
    c['admission_sha256'] = hashlib.sha256(p.read_bytes()).hexdigest()
    c['producer_sha256'] = digest(module.code_hashes())
    c['execution_authorized'] = True
    monkeypatch.setattr(module, 'load_prepared', lambda *args: copy.deepcopy(prepared))
    path = tmp_path/'config.json'; path.write_bytes(json_bytes(c))
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    return module.preflight(path, sha, now=1000)


def stub(job, directory, context):
    directory.mkdir()
    a = context['authority']; fold, arm = job
    fit = sorted((r for r in a['records'] if r['fold'] != fold), key=lambda r:r['image_id'])
    held = sorted((r for r in a['records'] if r['fold'] == fold), key=lambda r:r['image_id'])
    raw = b''.join(json_bytes(r)+b'\n' for r in predictions(dict(a, records=held)))
    (directory/'adapted.pt').write_bytes(b'generated-state-not-a-model')
    (directory/'held_predictions.jsonl').write_bytes(raw)
    r = dict(schema_version=1, method='leaf_dino_adaptation_v1', arm=arm, fold=fold,
        base_seed=BASE_SEED, actual_seed=BASE_SEED+fold, epochs=50, optimizer_steps=50,
        labels=list(LABELS), engineering=True, recipe=RECIPE, authority_sha256=digest(a),
        fit_image_ids=[r['image_id'] for r in fit], held_image_ids=[r['image_id'] for r in held],
        fit_items_sha256=digest([{k:r[k] for k in FIELDS} for r in fit]),
        held_items_sha256=digest([{k:r[k] for k in FIELDS} for r in held]),
        trainable_encoder_names=['norm.weight'], initialization_sha256=digest(fold),
        batch_schedule_sha256=digest(fold), anchor_sha256='a'*64, frozen_prefix_sha256='b'*64,
        encoder_identity=context['encoder_identity'], admission_sha256=context['config']['admission_sha256'],
        preprocess_identity=context['preprocess_identity'], producer_sha256=context['trainer_hashes'],
        device='cpu', training_losses=[1.]*50, outputs={name:hashlib.sha256((directory/name).read_bytes()).hexdigest()
            for name in ('adapted.pt','held_predictions.jsonl')}, adapted_bytes=27, complete=True)
    r['adapted_bytes'] = (directory/'adapted.pt').stat().st_size
    (directory/'receipt.json').write_bytes(json_bytes(r))


def fake_evaluate(authority, streams, *, incumbent):
    assert set(streams) == {'B','R'}
    assert all(len(rows) == 18 for rows in streams.values())
    return dict(complete=True, automatic_promotion=False, synthetic=True)


def test_fresh_exact_six_jobs_and_selected_export(tmp_path, monkeypatch):
    p = setup(tmp_path, monkeypatch); calls = []
    def worker(job, directory, context):
        calls.append(job); stub(job,directory,context)
    result = api().execute_campaign(p, execute=True, worker=worker,
        evaluator=fake_evaluate, now=lambda:1000)
    assert calls == [(f,a) for f in range(3) for a in ('B','R')]
    assert result['complete'] is True and result['automatic_promotion'] is False
    root = Path(p['config']['output_root'])
    environment=json.loads((root/'inputs/environment.json').read_bytes())
    assert environment['python'] and environment['platform']
    assert 'torch' in environment['packages'] and 'numpy' in environment['packages']
    (root/'unrelated-secret.txt').write_text('not selected')
    export = importlib.import_module('experiments.leaf_adaptation.export')
    target = tmp_path/'selected.tar.gz'; export.export_campaign(root,target)
    with tarfile.open(target) as archive:
        names = archive.getnames()
        assert sum(n.endswith('/adapted.pt') for n in names) == 6
        assert 'evaluation.json' in names and 'complete.json' in names
        assert 'inputs/environment.json' in names
        assert 'unrelated-secret.txt' not in names
        assert not any('weights.pt' in n or 'optimizer' in n for n in names)
    with pytest.raises(ValueError, match='fresh'):
        api().execute_campaign(p,execute=True,worker=worker,now=lambda:1000)
    assert len(calls) == 6


@pytest.mark.parametrize('failure', ['opt_in','config_auth','changed_config','changed_admission',
    'deadline','preexisting','worker','artifact','pair','receipt'])
def test_refusals_never_complete(tmp_path, monkeypatch, failure):
    p = setup(tmp_path,monkeypatch); root = Path(p['config']['output_root']); calls=[]
    if failure == 'config_auth': p['config']['execution_authorized'] = False
    if failure == 'changed_config': Path(p['config_path']).write_text('{}')
    if failure == 'changed_admission': Path(p['config']['admission_path']).write_text('{}')
    if failure == 'preexisting': root.mkdir()
    def worker(job,directory,context):
        calls.append(job)
        if failure == 'worker': raise ValueError('stub failed')
        stub(job,directory,context)
        if failure == 'artifact': (directory/'adapted.pt').write_bytes(b'tamper')
        if failure in ('pair','receipt'):
            path=directory/'receipt.json'; r=json.loads(path.read_bytes())
            if failure == 'pair' and job[1] == 'R': r['initialization_sha256']='0'*64
            if failure == 'receipt': r['actual_seed'] += 1
            path.write_bytes(json_bytes(r))
    with pytest.raises(ValueError):
        api().execute_campaign(p,execute=failure!='opt_in',worker=worker,
            evaluator=fake_evaluate,now=lambda:2001 if failure=='deadline' else 1000)
    assert not (root/'complete.json').exists()
    assert len(calls) <= 2


def test_preflight_is_read_only_and_rechecks_inputs(tmp_path,monkeypatch):
    p=setup(tmp_path,monkeypatch)
    assert not Path(p['config']['output_root']).exists()
    assert p['authority']['synthetic'] is True
    assert p['config_sha256'] == hashlib.sha256(Path(p['config_path']).read_bytes()).hexdigest()


def test_cli_check_no_training_or_optional_import(tmp_path,monkeypatch,capsys):
    p=setup(tmp_path,monkeypatch)
    import builtins
    from experiments.leaf_adaptation import runner
    original=builtins.__import__
    def guarded(name,*args,**kwargs):
        if name.split('.')[0] in ('torch','PIL','numpy','transformers'):
            pytest.fail('metadata check accessed optional runtime')
        return original(name,*args,**kwargs)
    monkeypatch.setattr(builtins,'__import__',guarded)
    monkeypatch.setattr(runner.time,'time',lambda:1000)
    assert runner.main(['check','--config',p['config_path'],
                        '--config-sha256',p['config_sha256']]) == 0
    result=json.loads(capsys.readouterr().out)
    assert result['fits'] == 6 and result['output_created'] is False
    assert not Path(p['config']['output_root']).exists()


def test_completed_inputs_changed_during_worker_refuse(tmp_path,monkeypatch):
    p=setup(tmp_path,monkeypatch)
    def worker(job,directory,context):
        stub(job,directory,context)
        Path(context['config']['admission_path']).write_text('{}')
    with pytest.raises(ValueError,match='admission'):
        api().execute_campaign(p,execute=True,worker=worker,evaluator=fake_evaluate,now=lambda:1000)
    assert not (Path(p['config']['output_root'])/'complete.json').exists()


def test_evaluation_cannot_tamper_previously_authenticated_fit(tmp_path,monkeypatch):
    p=setup(tmp_path,monkeypatch); root=Path(p['config']['output_root'])
    def evaluator(*args,**kwargs):
        (root/'jobs/fold-0-B/adapted.pt').write_bytes(b'changed-after-evaluation')
        return fake_evaluate(*args,**kwargs)
    with pytest.raises(ValueError,match='artifact'):
        api().execute_campaign(p,execute=True,worker=stub,evaluator=evaluator,now=lambda:1000)
    assert not (root/'complete.json').exists()


def test_export_tamper_refuses_without_archive(tmp_path,monkeypatch):
    p=setup(tmp_path,monkeypatch); root=Path(p['config']['output_root'])
    api().execute_campaign(p,execute=True,worker=stub,evaluator=fake_evaluate,now=lambda:1000)
    (root/'jobs/fold-0-B/adapted.pt').write_bytes(b'changed')
    export=importlib.import_module('experiments.leaf_adaptation.export')
    target=tmp_path/'bad.tar.gz'
    with pytest.raises(ValueError,match='identity'): export.export_campaign(root,target)
    assert not target.exists()


def test_remaining_queue_does_not_reserve_six_jobs_again(tmp_path,monkeypatch):
    p=setup(tmp_path,monkeypatch); clock=[1000]
    def worker(job,directory,context):
        stub(job,directory,context)
        clock[0] += 100
    result=api().execute_campaign(p,execute=True,worker=worker,
        evaluator=fake_evaluate,now=lambda:clock[0])
    assert clock[0] == 1600 and result['complete'] is True


def test_public_run_exports_and_records_exact_archive_digest(tmp_path,monkeypatch,capsys):
    p=setup(tmp_path,monkeypatch)
    from experiments.leaf_adaptation import runner
    real=api().execute_campaign
    monkeypatch.setattr(runner.time,'time',lambda:1000)
    monkeypatch.setattr(api(),'execute_campaign',lambda prepared,execute: real(
        prepared,execute=execute,worker=stub,evaluator=fake_evaluate,now=lambda:1000))
    assert runner.main(['run','--execute','--config',p['config_path'],
        '--config-sha256',p['config_sha256']]) == 0
    root=Path(p['config']['output_root'])
    receipt=json.loads((root/'export_receipt.json').read_bytes())
    assert receipt['sha256'] == hashlib.sha256((root/'selected.tar.gz').read_bytes()).hexdigest()
    assert json.loads(capsys.readouterr().out) == receipt


def test_source_receipt_binding_fields_refuse(tmp_path,monkeypatch):
    p=setup(tmp_path,monkeypatch)
    directory=tmp_path/'fit'; stub((0,'B'),directory,p)
    path=directory/'receipt.json'; original=json.loads(path.read_bytes())
    for key,value in [('authority_sha256','0'*64),('engineering',False),
        ('producer_sha256',{}),('admission_sha256','0'*64),('optimizer_steps',1),
        ('held_image_ids',[]),('preprocess_identity',{}),('recipe',{}),
        ('encoder_identity',{}),('complete',False),('training_losses',[float('inf')])]:
        changed=dict(original); changed[key]=value
        path.write_text(json.dumps(changed))
        with pytest.raises(ValueError): api().validate_receipt(directory,(0,'B'),p)


PRESERVED_MEMBERS = [
    'producer/experiments/leaf_adaptation/protocol.py', 'inputs/producers.json',
    'inputs/config.json', 'inputs/admission.json', 'inputs/prepared.json',
    'inputs/retained/incumbent_inventory.json', 'inputs/retained/inputs/source.json',
    'inputs/environment.json', 'campaign.json']


@pytest.mark.parametrize('name',PRESERVED_MEMBERS)
@pytest.mark.parametrize('phase',['evaluation','export'])
def test_preserved_provenance_never_rebased_to_mutated_copies(tmp_path,monkeypatch,name,phase):
    p=setup(tmp_path,monkeypatch); root=Path(p['config']['output_root'])
    def mutate():
        target=root/name
        target.write_bytes(target.read_bytes()+b'\n')
    def evaluator(*args,**kwargs):
        if phase == 'evaluation': mutate()
        return fake_evaluate(*args,**kwargs)
    if phase == 'evaluation':
        with pytest.raises(ValueError,match='provenance'):
            api().execute_campaign(p,execute=True,worker=stub,evaluator=evaluator,now=lambda:1000)
        assert not (root/'complete.json').exists()
    else:
        api().execute_campaign(p,execute=True,worker=stub,evaluator=evaluator,now=lambda:1000)
        mutate()
        # Updating the output snapshot is not authority to change admitted inputs.
        path=root/'complete.json'; complete=json.loads(path.read_bytes())
        complete['outputs'][name]=hashlib.sha256((root/name).read_bytes()).hexdigest()
        if name != 'inputs/environment.json':
            # Even rebasing a captured member hash cannot replace its independent
            # config/inventory/producer/reconstructed-authority contract.
            complete['provenance_sha256s'][name]=complete['outputs'][name]
        path.write_bytes(json_bytes(complete))
        before={str(f.relative_to(root)):f.read_bytes() for f in root.rglob('*') if f.is_file()}
        export=importlib.import_module('experiments.leaf_adaptation.export')
        with pytest.raises(ValueError,match='provenance'):
            export.export_campaign(root,tmp_path/'refused.tar.gz')
        assert before == {str(f.relative_to(root)):f.read_bytes() for f in root.rglob('*') if f.is_file()}
    assert not (tmp_path/'refused.tar.gz').exists()
