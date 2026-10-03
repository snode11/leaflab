import hashlib
import importlib
import json
from pathlib import Path
import sys
import time

import pytest


def module():
    assert importlib.util.find_spec('experiments.leaf_reference.investigator_rental') is not None, 'rental runner missing'
    return importlib.import_module('experiments.leaf_reference.investigator_rental')


def job(name, code, outputs):
    return dict(id=name, command=[sys.executable, '-c', code], outputs=outputs)


def test_queue_order_is_fixed_and_comparisons_use_one_fit():
    m=module()
    assert m.phase_names()==['fit']+[f'{scope}-{policy}' for scope in ('validation','external')
        for policy in ('learned','random','fixed','preview_contrast')]


def test_deadline_counts_setup_and_previous_spending():
    m=module()
    guard=m.budget_guard(started_at=1000, now=4600, hourly_rate=.62, spent_usd=20, max_hours=6)
    assert guard['deadline']==22600
    assert guard['projected_total_usd']==pytest.approx(143.72)
    with pytest.raises(ValueError,match='expired'):
        m.budget_guard(started_at=1000,now=22601,hourly_rate=.62,spent_usd=20,max_hours=6)
    with pytest.raises(ValueError):
        m.budget_guard(started_at=1000,now=1000,hourly_rate=30,spent_usd=20,max_hours=6)


@pytest.mark.parametrize('key,value',[('hourly_rate',float('nan')),('spent_usd',-1),('started_at',1100),('max_hours',7)])
def test_invalid_spending_fails(key,value):
    m=module(); args=dict(started_at=1000,now=1000,hourly_rate=.62,spent_usd=20,max_hours=6)
    args[key]=value
    with pytest.raises(ValueError): m.budget_guard(**args)


def test_completed_job_continues_only_after_output_authentication(tmp_path):
    m=module(); result=tmp_path/'value.txt'
    jobs=[job('one',"from pathlib import Path; p=Path('value.txt'); p.write_text('done')",['value.txt'])]
    m.run_jobs(jobs,tmp_path,fingerprint='a'*64,deadline=time.time()+30)
    stamp=result.stat().st_mtime_ns
    m.run_jobs(jobs,tmp_path,fingerprint='a'*64,deadline=time.time()+30)
    assert result.stat().st_mtime_ns==stamp
    result.write_text('corrupt')
    with pytest.raises(ValueError,match='output'):
        m.run_jobs(jobs,tmp_path,fingerprint='a'*64,deadline=time.time()+30)


def test_failed_job_blocks_later_jobs_and_no_blind_resume(tmp_path):
    m=module()
    jobs=[job('one',"from pathlib import Path; Path('partial').write_text('evidence'); raise SystemExit(3)",['partial']),
          job('two',"from pathlib import Path; Path('later').touch()",['later'])]
    with pytest.raises(RuntimeError): m.run_jobs(jobs,tmp_path,fingerprint='b'*64,deadline=time.time()+30)
    assert not (tmp_path/'later').exists()
    assert (tmp_path/'partial').read_text()=='evidence'
    with pytest.raises(ValueError,match='incomplete'):
        m.run_jobs(jobs,tmp_path,fingerprint='b'*64,deadline=time.time()+30)


def test_changed_recipe_refuses_adoption(tmp_path):
    m=module(); jobs=[job('one',"from pathlib import Path; Path('ok').touch()",['ok'])]
    m.run_jobs(jobs,tmp_path,fingerprint='a'*64,deadline=time.time()+30)
    with pytest.raises(ValueError,match='identity'):
        m.run_jobs(jobs,tmp_path,fingerprint='b'*64,deadline=time.time()+30)


@pytest.mark.parametrize('mutation',['missing','extra','bad_digest'])
def test_receipt_must_authenticate_every_declared_output(tmp_path,mutation):
    m=module();jobs=[job('one',"from pathlib import Path; Path('ok').touch()",['ok'])]
    m.run_jobs(jobs,tmp_path,fingerprint='a'*64,deadline=time.time()+30)
    path=tmp_path/'state/one.json';record=json.loads(path.read_text())
    if mutation=='missing': record['outputs']={}
    elif mutation=='extra':
        (tmp_path/'extra').touch();record['outputs']['extra']=hashlib.sha256(b'').hexdigest()
    else: record['outputs']['ok']='invalid'
    path.write_text(json.dumps(record))
    jobs.append(job('two',"from pathlib import Path; Path('later').touch()",['later']))
    with pytest.raises(ValueError,match='output'):
        m.run_jobs(jobs,tmp_path,fingerprint='a'*64,deadline=time.time()+30)
    assert not (tmp_path/'later').exists()


def test_export_contains_only_selected_explicit_files(tmp_path):
    m=module(); (tmp_path/'selected.pt').write_bytes(b'selected')
    (tmp_path/'last.pt').write_bytes(b'large optimizer')
    archive=tmp_path/'result.tar.gz'
    receipt=m.export_results(tmp_path,archive,['selected.pt'])
    import tarfile
    with tarfile.open(archive) as bundle:
        assert bundle.getnames()==['selected.pt']
    assert receipt['sha256']==hashlib.sha256(archive.read_bytes()).hexdigest()
    assert json.loads(Path(str(archive)+'.json').read_text())['members']==['selected.pt']
    assert m.verify_results(archive)['bytes']==archive.stat().st_size
    with pytest.raises(ValueError): m.export_results(tmp_path,archive,['selected.pt'])


def test_result_verifier_rejects_archive_or_receipt_corruption(tmp_path):
    m=module(); (tmp_path/'selected.pt').write_bytes(b'selected')
    archive=tmp_path/'result.tar.gz';m.export_results(tmp_path,archive,['selected.pt'])
    receipt=Path(str(archive)+'.json');record=json.loads(receipt.read_text())
    record['member_sha256']['selected.pt']='0'*64;receipt.write_text(json.dumps(record))
    with pytest.raises(ValueError): m.verify_results(archive)


def test_export_rejects_traversal_links_and_optimizer_states(tmp_path):
    m=module(); (tmp_path/'last.pt').write_bytes(b'state')
    (tmp_path/'linked').symlink_to(tmp_path/'last.pt')
    for name in ('../private','linked','last.pt'):
        with pytest.raises(ValueError): m.export_results(tmp_path,tmp_path/'out.tar.gz',[name])
    assert not (tmp_path/'out.tar.gz').exists()


def test_prepare_changes_only_root_and_preserves_conflicts(tmp_path):
    m=module(); folder=tmp_path/'data/manifests';folder.mkdir(parents=True)
    (tmp_path/'data/images').mkdir()
    originals={}
    for name in ('source','validation','heldout'):
        originals[name]=dict(image_root='/old/computer',items=[{'image_id':name}],synthetic=True)
        (folder/(name+'.json')).write_text(json.dumps(originals[name]))
    m.prepare(tmp_path)
    m.prepare(tmp_path)
    for name in originals:
        expected=dict(originals[name],image_root=str(tmp_path/'data/images'))
        assert json.loads((tmp_path/f'prepared/{name}.json').read_text())==expected
    (tmp_path/'prepared/source.json').write_text('{}')
    with pytest.raises(ValueError,match='differs'): m.prepare(tmp_path)


def test_kit_verification_rejects_changed_file(tmp_path):
    m=module(); file=tmp_path/'config.json';file.write_text('{}')
    (tmp_path/'KIT_MANIFEST.json').write_text(json.dumps(dict(files={
        'config.json':dict(sha256=hashlib.sha256(b'{}').hexdigest(),bytes=2)})))
    assert m.verify_kit(tmp_path)==1
    file.write_text('{ }')
    with pytest.raises(ValueError): m.verify_kit(tmp_path)


def test_jobs_have_exact_outputs_and_fixed_arguments(tmp_path):
    m=module(); jobs=m.study_jobs(tmp_path,device='cuda',deadline=1234567890)
    assert [j['id'] for j in jobs]==m.phase_names()
    assert jobs[0]['outputs']==['results/fit/selected.pt','results/fit/history.json']
    assert jobs[-1]['outputs']==['results/external-preview_contrast/predictions.jsonl',
        'results/external-preview_contrast/predictions.jsonl.binding.json',
        'results/external-preview_contrast/metrics.json']
    assert '--deadline' in jobs[0]['command']


def test_recipe_cannot_silently_change_real_science(tmp_path):
    m=module(); p=tmp_path/'experiments/leaf_reference/investigator_rental';p.mkdir(parents=True)
    recipe=dict(schema_version=1,synthetic=False,fit=m.RECIPE)
    (p/'recipe.json').write_text(json.dumps(recipe))
    assert m.load_recipe(tmp_path)['fit']==m.RECIPE
    recipe['fit']={**m.RECIPE,'epochs':99}
    (p/'recipe.json').write_text(json.dumps(recipe))
    with pytest.raises(ValueError): m.load_recipe(tmp_path)


def test_cli_has_readiness_run_and_detached_launch():
    m=module(); parser=m.parser()
    assert parser.parse_args(['preflight','--root','/tmp/kit']).operation=='preflight'
    args=parser.parse_args(['launch','--started-at','1000','--hourly-rate','.62','--spent-usd','20'])
    assert args.operation=='launch' and args.device=='cuda'


def test_smoke_step_disables_tf32_and_restores_caller_flags(tmp_path,monkeypatch):
    m=module()
    assert hasattr(m,'smoke_step'), 'precision-bound smoke step missing'
    import torch
    from experiments.leaf_reference import investigator_train as base
    class Tiny(torch.nn.Module):
        def __init__(self):
            super().__init__();self.value=torch.nn.Parameter(torch.tensor(1.0))
    model=Tiny()
    def encode(*args):
        assert torch.backends.cudnn.allow_tf32 is False
        assert torch.backends.cuda.matmul.allow_tf32 is False
        return model.value.square().view(1)
    monkeypatch.setattr(base,'_encode',encode)
    monkeypatch.setattr(base,'_classifier_losses',lambda model,features,labels,paths:features)
    old=torch.backends.cudnn.allow_tf32
    torch.backends.cudnn.allow_tf32=True
    try:
        m.smoke_step(model,[dict(item=dict(image_id='train-only',label_id='early_blight'))],
            dict(m.RECIPE),torch.device('cpu'))
        assert model.value.grad.item()==2
        assert torch.backends.cudnn.allow_tf32 is True
    finally: torch.backends.cudnn.allow_tf32=old


def generated_root(tmp_path):
    m=module()
    from PIL import Image
    from experiments.leaf_reference.data import LABELS
    # A portable generated kit exercises real optimizer and inference, not disease efficacy.
    root=tmp_path; images=root/'data/images'; images.mkdir(parents=True)
    rows=[]
    for split,sources in [('train',('plantseg','plantvillage')),('validation',('plantseg','plantvillage')),
                          ('external',('plantcity','imtiaz')),('test',('plantseg',))]:
        for source in sources:
            for label in LABELS:
                key=f'{source}-{split}-{label}'; file=images/(key+'.png')
                Image.new('RGB',(72,80),(20+len(rows)*8,60,100)).save(file)
                rows.append(dict(image_id=key,group_id=key,dataset_id=source,split=split,label_id=label,
                    eligibility='leaf',image_path=file.name,image_sha256=hashlib.sha256(file.read_bytes()).hexdigest()))
    (root/'cohort.json').write_text('{"generated":true}\n')
    base=dict(schema_version=1,synthetic=True,workflow='automatic_leaf_whole_image_v1',
              input_kind='whole_image',image_root=str(images),labels=list(LABELS),
              source_cohort=str(root/'cohort.json'),source_cohort_sha256=m.digest(root/'cohort.json'))
    for name,items in [('source',[r for r in rows if r['split'] in ('train','validation')]),
                       ('validation',[r for r in rows if r['split']=='validation']),
                       ('heldout',[r for r in rows if r['split'] in ('external','test')])]:
        m.write_json(root/f'data/manifests/{name}.json',dict(base,items=items))
    m.write_json(root/'experiments/leaf_reference/investigator_rental/recipe.json',
        dict(schema_version=1,synthetic=True,fit={**m.RECIPE,'epochs':1,'policy_epochs':1,'image_size':64,'threads':1}))
    m.write_json(root/'data/manifests/receipt.json',dict(schema_version=1,outputs={
        name:dict(filename=name+'.json',count=len(json.loads((root/f'data/manifests/{name}.json').read_text())['items']),
                  sha256=m.digest(root/f'data/manifests/{name}.json')) for name in ('source','validation','heldout')}))
    return root


def test_complete_generated_queue_retains_cpu_loadable_selected_model(tmp_path):
    m=module();root=generated_root(tmp_path)
    m.write_json(root/'KIT_MANIFEST.json',dict(files={str(p.relative_to(root)):dict(bytes=p.stat().st_size,
        sha256=m.digest(p)) for p in root.rglob('*') if p.is_file()}))
    # Subprocesses use the existing producer code but all generated data/results stay in this isolated root.
    import os
    previous=os.environ.get('PYTHONPATH')
    os.environ['PYTHONPATH']=str(Path(__file__).resolve().parents[1])
    guard=m.budget_guard(started_at=time.time(),now=time.time(),hourly_rate=.62,spent_usd=20,max_hours=.1)
    try:
        result=m.run_study(root,device='cpu',guard=guard)
        assert result['status']=='complete'
        archive=root/'investigator_results.tar.gz'
        assert archive.is_file()
        from experiments.leaf_reference.investigator_gpu_train import load_investigator_checkpoint
        model,metadata=load_investigator_checkpoint(root/'results/fit/selected.pt',device='cpu')
        assert metadata['complete'] and next(model.parameters()).device.type=='cpu'
        assert m.run_study(root,device='cpu',guard=guard)==result
        receipt=json.loads(Path(str(archive)+'.json').read_text())
        assert not any(name.endswith('last.pt') for name in receipt['members'])
        assert len([name for name in receipt['members'] if name.endswith('/metrics.json')])==8
    finally:
        if previous is None: os.environ.pop('PYTHONPATH',None)
        else: os.environ['PYTHONPATH']=previous


def test_portable_archive_runs_detached_from_clean_extraction(tmp_path,monkeypatch):
    m=module();root=generated_root(tmp_path/'inputs')
    from experiments.leaf_reference import investigator_package as package
    import os
    import subprocess
    import tarfile
    # Real dependency closure, generated pixels/initializer only.
    for name,raw in package._code_files(Path(__file__).resolve().parents[1]).items():
        if name.endswith('/recipe.json'): continue
        target=root/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    encoder=tmp_path/'generated.pth';encoder.write_bytes(b'generated unused initializer')
    monkeypatch.setattr(package,'ENCODER_SHA256',m.digest(encoder))
    archive=tmp_path/'portable.tar.gz'
    receipt=package.build_kit(root,root/'data/manifests',encoder,archive,synthetic=True)
    assert package.verify_archive(archive)==receipt
    unpack=tmp_path/'unpacked';unpack.mkdir()
    with tarfile.open(archive) as bundle: bundle.extractall(unpack,filter='data')
    kit=unpack/package.ROOT
    env=dict(os.environ,PYTHONPATH='',PYTHONDONTWRITEBYTECODE='1')
    command=[sys.executable,'-m','experiments.leaf_reference.investigator_rental','launch',
             '--device','cpu','--started-at',str(time.time()),'--hourly-rate','.62','--spent-usd','20','--max-hours','.1']
    launched=subprocess.run(command,cwd=kit,env=env,text=True,capture_output=True,timeout=15)
    assert launched.returncode==0,launched.stderr
    pid=json.loads(launched.stdout)['pid']
    assert os.getsid(pid)==pid  # Not attached to the launcher/terminal's session.
    end=time.time()+90
    while time.time()<end and not (kit/'state/completion.json').exists():
        state=kit/'state/queue-state.json'
        if state.exists() and json.loads(state.read_text())['status']=='failed':
            pytest.fail(state.read_text())
        time.sleep(.2)
    assert (kit/'state/completion.json').exists(), list((kit/'state').glob('*'))
    assert m.verify_results(kit/'investigator_results.tar.gz')['bytes']>0
