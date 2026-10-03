"""Injected inert jobs exercise campaign publication; never real fitting."""
import importlib
import json
from pathlib import Path

import pytest


def api():
    return importlib.import_module('experiments.leaf_refinement.campaign')


def budget():
    return dict(started_at=0.,deadline=1000.,max_compute_seconds=900.,preservation_seconds=10.,
                cumulative_ceiling='300',observed_spend='30',outstanding='0',reserve='120',
                hourly_rate='0.5',storage_transfer='1',
                job_seconds=dict(source_fit=1.,decision=1.,final_fit=1.,target_predict=1.))


def identity():
    return dict(schema_version=1,synthetic=True,protocol_sha256='a'*64,source_sha256='b'*64,
                encoder_sha256='c'*64,code_sha256='d'*64)


def executor(calls, outcome='M', fail=None):
    def run(job, directory, context):
        calls.append(job['id'])
        if job['phase']==fail:
            raise RuntimeError('injected uncertainty')
        if job['phase']=='target_predict':
            assert (directory.parent.parent/'final_seal.json').exists()
        if job['phase']=='decision':
            result=dict(schema_version=1,complete=True,valid=True,outcome=outcome,
                        input_sha256=context['source_receipts_sha256'])
        else:
            name='head.pt' if job['phase'].endswith('fit') else 'predictions.jsonl'
            (directory/name).write_bytes(job['id'].encode())
            result=dict(schema_version=1,complete=True,outputs={name:api().file_sha256(directory/name)})
        return result
    return run


@pytest.mark.parametrize('outcome,fits,targets',[('no_go',9,0),('P',12,2820),('M',15,5640)])
def test_finite_branches(outcome,fits,targets):
    p=api().planned_work(outcome)
    assert p['fits']==fits and p['target_predictions']==targets and p['head_fit_epochs']==fits*50
    with pytest.raises(ValueError):api().planned_work('A')


@pytest.mark.parametrize('outcome,count',[('no_go',10),('P',16),('M',22)])
def test_execute_resume_and_seal(tmp_path,outcome,count):
    calls=[]; root=tmp_path/'campaign'
    r=api().execute_campaign(root,identity(),budget(),executor(calls,outcome),now=lambda:1.)
    assert r['outcome']==outcome and len(calls)==count
    before={str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}
    def forbidden(*args):raise AssertionError('completed job relaunched')
    assert api().execute_campaign(root,identity(),budget(),forbidden,now=lambda:2.)==r
    assert before=={str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}
    if outcome=='no_go':assert not (root/'final_seal.json').exists()


def test_changed_input_refuses_before_executor(tmp_path):
    root=tmp_path/'run';calls=[]
    api().execute_campaign(root,identity(),budget(),executor(calls,'no_go'),now=lambda:1.)
    changed=identity();changed['code_sha256']='e'*64
    with pytest.raises(ValueError):api().execute_campaign(root,changed,budget(),executor(calls),now=lambda:1.)
    assert len(calls)==10


def test_uncertain_job_is_not_relaunched(tmp_path):
    calls=[]; root=tmp_path/'run'
    with pytest.raises(RuntimeError):api().execute_campaign(root,identity(),budget(),executor(calls,fail='source_fit'),now=lambda:1.)
    with pytest.raises(ValueError,match='uncertain'):api().execute_campaign(root,identity(),budget(),executor(calls),now=lambda:1.)
    assert len(calls)==1


def test_completed_no_go_resume_does_not_reserve_unreachable_work(tmp_path):
    calls=[];root=tmp_path/'run';b=budget();b.update(max_compute_seconds=40.,deadline=40.)
    first=api().execute_campaign(root,identity(),b,executor(calls,'no_go'),now=lambda:1.)
    assert api().execute_campaign(root,identity(),b,executor(calls),now=lambda:15.)==first
    assert len(calls)==10


def test_partial_compatible_source_receipts_reserve_only_remaining_jobs(tmp_path,monkeypatch):
    calls=[];root=tmp_path/'run';b=budget();b.update(max_compute_seconds=40.,deadline=40.)
    original=api().publish
    def interrupt_after_receipt(path,value):
        original(path,value)
        if str(path).endswith('source-A-2/receipt.json'):raise RuntimeError('between completed jobs')
    monkeypatch.setattr(api(),'publish',interrupt_after_receipt)
    with pytest.raises(RuntimeError):api().execute_campaign(root,identity(),b,executor(calls,'no_go'),now=lambda:1.)
    assert len(calls)==6
    monkeypatch.setattr(api(),'publish',original)
    result=api().execute_campaign(root,identity(),b,executor(calls,'no_go'),now=lambda:14.)
    assert result['outcome']=='no_go' and len(calls)==10


def test_corrupt_completed_artifact_refuses_no_repair(tmp_path):
    calls=[];root=tmp_path/'run'
    api().execute_campaign(root,identity(),budget(),executor(calls,'M'),now=lambda:1.)
    head=next(root.glob('jobs/source-*/head.pt'));head.write_bytes(b'changed')
    with pytest.raises(ValueError):api().execute_campaign(root,identity(),budget(),executor(calls),now=lambda:1.)
    assert len(calls)==22 and head.read_bytes()==b'changed'


@pytest.mark.parametrize('change',[dict(observed_spend='299'),dict(deadline=5.),dict(hourly_rate='NaN'),dict(cumulative_ceiling='301'),dict(outstanding=None)])
def test_budget_refuses_before_output(tmp_path,change):
    b=budget();b.update(change);root=tmp_path/'run';calls=[]
    with pytest.raises(ValueError):api().execute_campaign(root,identity(),b,executor(calls),now=lambda:1.)
    assert not root.exists() and not calls


def test_deadline_expiry_preserves_uncertain_completion(tmp_path):
    clock=[1.];calls=[];base=executor(calls,'M')
    def expired(*args):
        value=base(*args);clock[0]=1001.;return value
    with pytest.raises(ValueError):api().execute_campaign(tmp_path/'run',identity(),budget(),expired,now=lambda:clock[0])
    assert len(calls)==1


def test_per_job_bound_overrun_is_uncertain_even_inside_campaign_clock(tmp_path):
    clock=[1.];calls=[];base=executor(calls)
    def slow(*args):
        result=base(*args);clock[0]+=2.;return result
    with pytest.raises(ValueError,match='job time bound'):
        api().execute_campaign(tmp_path/'run',identity(),budget(),slow,now=lambda:clock[0])
    assert len(calls)==1 and not list((tmp_path/'run').glob('jobs/*/receipt.json'))


def test_lock_refuses_concurrent_owner(tmp_path):
    import fcntl
    root=tmp_path/'run';root.mkdir();lock=root/'.campaign.lock'
    with lock.open('a') as handle:
        fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with pytest.raises(ValueError,match='locked'):
            api().execute_campaign(root,identity(),budget(),executor([]),now=lambda:1.)


def test_symlink_root_and_output_refuse_without_target_mutation(tmp_path):
    target=tmp_path/'target';target.mkdir();link=tmp_path/'run';link.symlink_to(target,target_is_directory=True)
    with pytest.raises(ValueError):api().execute_campaign(link,identity(),budget(),executor([]),now=lambda:1.)
    assert not list(target.iterdir())


def test_executor_cannot_publish_unsafe_output(tmp_path):
    def unsafe(job,directory,context):
        return dict(schema_version=1,complete=True,outputs={'../outside':'a'*64})
    with pytest.raises(ValueError):api().execute_campaign(tmp_path/'run',identity(),budget(),unsafe,now=lambda:1.)


def test_actual_generated_head_fits_queue_and_exact_resume(tmp_path):
    """Eighteen inert feature rows; actual fixed50epoch P/A/M hooks, no encoder."""
    import hashlib
    import torch
    from test_evaluate import fixture
    from experiments.leaf_refinement.runtime import PREPROCESS_IDENTITY
    a, streams, expected, cpu = fixture()
    rows = [dict(r, image_sha256=hashlib.sha256(r['image_id'].encode()).hexdigest())
            for r in a['records'] if r['image_id'].endswith('-0')]
    a['records'] = rows
    incumbent = dict(streams['I'], rows=[dict(r, labels=a['labels'], predicted_label=r['label_id'],
        probabilities=[float(label==r['label_id']) for label in a['labels']]) for r in rows])
    examples=[{k:r[k] for k in ('image_id','group_id','dataset_id','label_id','image_sha256')}
              for r in rows if r['fold'] in (0,1)]
    cpu['examples']=examples
    for graph in cpu['graphs'].values():
        graph['cases']=[dict(image_id=r['image_id'],mode=mode,latency_seconds=[.01]*20,p95_seconds=.01,passed=True)
                        for r in examples for mode in ('automatic','focus')]
    class Generated:
        identity=dict(schema_version=1,encoder_identity={'weights_sha256':'a'*64},preprocess_identity=PREPROCESS_IDENTITY)
        def get(self,row):
            value=torch.arange(384,dtype=torch.float32)+1
            return value,value.expand(400,-1).clone()
    cache=Generated()
    run=api().make_training_executor(a,cache,incumbent,cpu,
        expected_cpu_identities={arm:expected[arm]['runtime_identity'] for arm in ('P','A','M')})
    b=budget(); b['job_seconds']={p:30. for p in b['job_seconds']}
    bound=dict(identity(),executor_sha256=run.input_sha256)
    root=tmp_path/'queue'
    old_threads=torch.get_num_threads();torch.set_num_threads(2)
    try:
        result=api().execute_campaign(root,bound,b,run,now=lambda:1.)
        assert result['outcome']=='no_go' and len(result['receipts'])==10
        assert json.loads((root/'analysis.json').read_bytes())['outcome']=='no_go'
        assert result['artifacts']['provenance.json']==api().file_sha256(root/'provenance.json')
        from experiments.leaf_refinement.export import export_campaign, verify_export
        archived=export_campaign(root,tmp_path/'selected.tar.gz')
        assert verify_export(tmp_path/'selected.tar.gz',archived)==archived
        assert 'producer/train.py' in archived['files'] and 'producer/campaign.py' in archived['files']
        receipts=[json.loads(p.read_bytes()) for p in root.glob('jobs/source-*/fit/receipt.json')]
        assert len(receipts)==9 and all(r['engineering'] and r['epochs']==50 for r in receipts)
        before={str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}
        def forbidden(*args):raise AssertionError('cache replayed')
        cache.get=forbidden
        assert api().execute_campaign(root,bound,b,run,now=lambda:2.)==result
        assert before=={str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}
    finally:
        torch.set_num_threads(old_threads)


def test_streaming_target_shared_encoder_seal_and_hash_guard(tmp_path):
    import hashlib
    import torch
    from PIL import Image
    from test_train import authority as source_rows, GeneratedCache
    from experiments.leaf_refinement import train
    from experiments.leaf_refinement.evaluate import identity_digest
    rows=source_rows(); cache=GeneratedCache(); root=tmp_path/'queue'; jobs=root/'jobs'; jobs.mkdir(parents=True)
    final=jobs/'final-P-20260926'; final.mkdir()
    receipt=train.fit_head(rows,cache,final/'fit',arm='P',fold=None,seed=20260926,
                          authority=rows,max_seconds=30,engineering=True)
    source=[dict({k:v for k,v in r.items() if k!='fold'},image_path=r['image_id'].replace(':','_')+'.png',eligibility='leaf') for r in rows]
    source += [dict(source[i],image_id='validation-'+str(i),group_id='validation-'+str(i),
                    image_sha256=hashlib.sha256(str(i).encode()).hexdigest(),split='validation') for i in (0,6,12)]
    source.sort(key=lambda r:r['image_id'])
    image_root=tmp_path/'images'; image_root.mkdir(); targets=[]
    for dataset,split in (('plantseg','test'),('plantcity','external'),('imtiaz','external')):
        for label in ('early_blight','late_blight','leaf_mold'):
            key=f'{dataset}-{label}'; path=image_root/(key+'.png')
            Image.new('RGB',(8,8),(len(targets)*20,1,2)).save(path)
            targets.append(dict(image_id=key,group_id=key,dataset_id=dataset,label_id=label,split=split,
                image_path=path.name,image_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),eligibility='leaf'))
    targets.sort(key=lambda r:r['image_id'])
    bundle=dict(source_manifest_sha256='a'*64,target_manifest_sha256='b'*64,cohort_sha256='c'*64,
        source_items_sha256=identity_digest(source),target_items_sha256=identity_digest(targets),
        source_items=source,items=targets,labels=list(train.LABELS),synthetic=True)
    admission=tmp_path/'admission.json';admission.write_text('{}')
    calls=[]
    class Encoder(torch.nn.Module):
        def forward_features(self,value):
            calls.append('image')
            return dict(x_norm_clstoken=torch.ones(1,384),x_norm_patchtokens=torch.ones(1,400,384))
    def factory(path):
        calls.append('load');return Encoder(),cache.identity['encoder_identity']
    run=api().make_target_executor(bundle,admission,image_root,
                expected_encoder_identity=cache.identity['encoder_identity'],encoder_factory=factory)
    context={'final_seal_sha256':'d'*64,'max_seconds':30}
    job=dict(id='target-P-20260926',phase='target_predict',arm='P',base_seed=20260926,expected_rows=940)
    directory=jobs/job['id'];directory.mkdir()
    with pytest.raises(ValueError):run(job,directory,context)
    assert not calls
    api().publish(final/'receipt.json',dict(result={'outputs':{'fit/head.pt':api().file_sha256(final/'fit/head.pt'),
                                                           'fit/receipt.json':api().file_sha256(final/'fit/receipt.json')}}))
    api().publish(root/'final_seal.json',dict(final_receipts={final.name:api().file_sha256(final/'receipt.json')}))
    context['final_seal_sha256']=api().file_sha256(root/'final_seal.json')
    result=run(job,directory,context)
    assert calls.count('load')==1 and calls.count('image')==9
    records=[json.loads(line) for line in (directory/'predictions.jsonl').read_bytes().splitlines()]
    assert len(records)==9 and {r['image_id'] for r in records}=={r['image_id'] for r in targets}
    assert result['outputs']['predictions.jsonl']==api().file_sha256(directory/'predictions.jsonl')
    assert not list(root.rglob('*.features'))
    (image_root/targets[0]['image_path']).write_bytes(b'changed')
    other=jobs/'another';other.mkdir()
    with pytest.raises(ValueError):run(job,other,context)
    assert not list(other.iterdir()) and calls.count('load')==1 and calls.count('image')==9
