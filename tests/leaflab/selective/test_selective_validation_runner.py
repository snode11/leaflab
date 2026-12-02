from dataclasses import asdict
import json
import multiprocessing
import time
import pytest
from tests.leaflab._support.selective_validation_generated import (
    panel_and_scores,GeneratedScope,GeneratedFold,SlowScope,MalformedScope,BadCloseScope,WrongFold,
    fake_image,healthy_monitor)
from leaflab.selective.validation_runner import main,collect_generated,sample_resources
from leaflab.selective.validation_inputs import freeze_panel,ScoreRow
from leaflab.selective.evaluation import evaluate_panel
from leaflab.selective.validation_outputs import publish_validation
from tests.leaflab._support.selective_validation_generated import full_documents
from tests.leaflab.selective.test_selective_validation_inputs import full_selection


def forbidden_factory(spec):
    raise AssertionError('resume must not construct worker')


def scalar_resource_root(tmp_path):
    from leaflab.storage.files import write_blob
    root=tmp_path/'resources';root.mkdir(mode=0o700)
    for name in ('inputs.json','arrivals.jsonl','runtime.json'):write_blob(root/name,b'old\n')
    return root


def scalar_ps(monkeypatch,*,kind='valid'):
    import os,subprocess
    from types import SimpleNamespace
    def run(*args,**kwargs):
        assert args[0]==['ps','-axo','pid=,ppid=,rss='] and kwargs['timeout']==.25
        if kind=='timeout':raise subprocess.TimeoutExpired('ps',.25)
        return SimpleNamespace(stdout='bad\n' if kind=='malformed' else f'{os.getpid()} 1 100\n')
    monkeypatch.setattr('subprocess.run',run)


def test_sampler_repair_real_checkpoint_rename_reenumerates_once(tmp_path,monkeypatch):
    import os
    from pathlib import Path
    from leaflab.selective.validation_outputs import checkpoint
    root=scalar_resource_root(tmp_path);scalar_ps(monkeypatch)
    real_replace=os.replace;real_iterdir=Path.iterdir;samples=[];scans=[]
    def replace(src,dst):
        def listed(path):
            entries=list(real_iterdir(path));scans.append(entries)
            if len(scans)==1:real_replace(src,dst)
            return iter(entries)
        with monkeypatch.context() as patcher:
            patcher.setattr(Path,'iterdir',listed)
            samples.append(sample_resources(None,root))
    monkeypatch.setattr(os,'replace',replace)
    checkpoint(root,'runtime.json',b'new-runtime\n')
    assert samples[0]['rss_bytes']==102400 and samples[0]['output_bytes']==20
    assert len(scans)==2 and {p.name for p in root.iterdir()}=={'inputs.json','arrivals.jsonl','runtime.json'}


@pytest.mark.parametrize('name',['.checkpoint-abc12_34','.pending-'+'a'*32])
def test_sampler_repair_active_temporary_bytes_counted(tmp_path,name):
    from leaflab.storage.files import write_blob
    from leaflab.selective.validation_runner import output_census
    root=scalar_resource_root(tmp_path);write_blob(root/name,b'x'*37)
    assert output_census(root)==49


@pytest.mark.parametrize('name',['.checkpoint-abc12_34','.pending-'+'a'*32,'runtime.json',
    '.checkpoint-wrong','.pending-'+'a'*31,'unknown.tmp'])
def test_sampler_repair_missing_entries_bounded_and_exact(tmp_path,monkeypatch,name):
    from pathlib import Path
    from leaflab.selective.validation_runner import output_census
    root=scalar_resource_root(tmp_path);scans=[]
    if name=='runtime.json':(root/name).unlink()  # Only this generated missing-file fixture.
    def listed(path):scans.append(path);return iter([root/name])
    monkeypatch.setattr(Path,'iterdir',listed)
    with pytest.raises((OSError,ValueError)):output_census(root)
    assert len(scans)==(2 if name in ('.checkpoint-abc12_34','.pending-'+'a'*32) else 1)


@pytest.mark.parametrize('unsafe',['symlink','hardlink','directory','owner','root_mode','root_replaced'])
def test_sampler_repair_unsafe_root_or_entry_refuses(tmp_path,monkeypatch,unsafe):
    import os
    from pathlib import Path
    from types import SimpleNamespace
    from leaflab.storage.errors import StorageError
    from leaflab.selective.validation_runner import output_census
    root=scalar_resource_root(tmp_path)
    if unsafe=='symlink':(root/'extra').symlink_to(root/'inputs.json')
    elif unsafe=='hardlink':os.link(root/'inputs.json',root/'extra')
    elif unsafe=='directory':(root/'extra').mkdir()
    elif unsafe=='root_mode':root.chmod(0o755)
    elif unsafe=='owner':
        original=Path.lstat
        def lstat(path,*args,**kwargs):
            value=original(path,*args,**kwargs)
            if path==root/'inputs.json':
                return SimpleNamespace(st_mode=value.st_mode,st_nlink=value.st_nlink,st_uid=os.getuid()+1)
            return value
        monkeypatch.setattr(Path,'lstat',lstat)
    else:
        original=Path.iterdir
        def listed(path):
            entries=list(original(path))
            root.rename(tmp_path/'old-root');root.mkdir(mode=0o700)
            return iter(entries)
        monkeypatch.setattr(Path,'iterdir',listed)
    with pytest.raises((StorageError,OSError,ValueError)):output_census(root)


@pytest.mark.parametrize('kind',['timeout','malformed','missing_pid','disk'])
def test_sampler_repair_independent_unknown_components_and_receipt(tmp_path,monkeypatch,kind):
    from types import SimpleNamespace
    from leaflab.selective.validation_runner import _guard,StopCollection
    root=scalar_resource_root(tmp_path);scalar_ps(monkeypatch,kind=kind)
    if kind=='disk':monkeypatch.setattr('shutil.disk_usage',lambda _: (_ for _ in ()).throw(OSError('private scalar error')))
    sample=sample_resources(424242 if kind=='missing_pid' else None,root)
    assert sample['output_bytes']==12
    assert sample['rss_bytes']==(102400 if kind=='disk' else None)
    assert (sample['free_bytes'] is None)==(kind=='disk')
    journal=SimpleNamespace(root=root,runtime={'sampled_peak_rss_bytes':None})
    with pytest.raises(StopCollection,match='resource_unknown'):
        _guard(None,lambda _:sample,journal,7200.,lambda:1.,lambda:False)
    receipt=journal.runtime['resource_failure']
    assert receipt==dict(source='monitor',sample=sample,
        unknown_components=['free_bytes' if kind=='disk' else 'rss_bytes'])
    assert 'private' not in json.dumps(receipt) and str(root) not in json.dumps(receipt)


@pytest.mark.parametrize('basis',['sample','actual'])
def test_sampler_repair_secondary_census_and_max_quota(tmp_path,monkeypatch,basis):
    from types import SimpleNamespace
    from leaflab.selective import validation_runner as runner
    root=scalar_resource_root(tmp_path);calls=[]
    def census(path):calls.append(path);return 11 if basis=='actual' else 1
    monkeypatch.setattr(runner,'output_census',census)
    sample=dict(rss_bytes=1,free_bytes=20*2**30,output_bytes=11 if basis=='sample' else 1)
    journal=SimpleNamespace(root=root,runtime={'sampled_peak_rss_bytes':None})
    from leaflab.selective.validation_inputs import LIMITS
    with pytest.raises(runner.StopCollection,match='output_limit'):
        runner._guard(None,lambda _:sample,journal,7200.,lambda:1.,lambda:False,dict(LIMITS,output_bytes=10))
    assert calls==[root]


def test_sampler_repair_secondary_unknown_retains_original_sample(tmp_path,monkeypatch):
    from types import SimpleNamespace
    from leaflab.selective import validation_runner as runner
    root=scalar_resource_root(tmp_path)
    def census(path):raise FileNotFoundError('do not retain this private path')
    monkeypatch.setattr(runner,'output_census',census)
    sample=dict(rss_bytes=1,free_bytes=20*2**30,output_bytes=12)
    journal=SimpleNamespace(root=root,runtime={'sampled_peak_rss_bytes':None})
    with pytest.raises(runner.StopCollection,match='resource_unknown'):
        runner._guard(None,lambda _:sample,journal,7200.,lambda:1.,lambda:False)
    assert journal.runtime['resource_failure']==dict(source='secondary_output_census',sample=sample,
        unknown_components=['output_bytes'],actual_output_bytes=None)


def test_cli_refuses_before_reading_or_creating(tmp_path,monkeypatch):
    def forbidden(*args,**kwargs):
        raise AssertionError('input/native read')
    monkeypatch.setattr('pathlib.Path.read_bytes',forbidden)
    monkeypatch.setattr('pathlib.Path.mkdir',forbidden)
    assert main(['check','--request',str(tmp_path/'approve.json')])==3
    assert main(['run','--request',str(tmp_path/'approve.json'),'--output',str(tmp_path/'out')])==3
    assert main(['--help'])==0


def test_real_spawn_generated_collection_and_durable_reservations(tmp_path):
    panel,_=panel_and_scores(mixed=True); root=tmp_path/'run'
    observed=[]
    def monitor(pid):
        if pid:
            observed.append(pid)
            doc=json.loads((root/'runtime.json').read_bytes())
            assert doc['events']
        return healthy_monitor(pid)
    value=collect_generated(panel,scope_factory=GeneratedScope,fold_factory=GeneratedFold,
        read_image=fake_image,monitor=monitor,cancelled=lambda:False,output_root=root)
    assert value['complete'] is True and observed
    assert value['runtime']['counts']['scope_loads']==1
    assert value['runtime']['counts']['text_encodes']==10
    assert value['runtime']['counts']['image_completed']==5
    assert value['runtime']['counts']['specialist_completed']==1
    assert value['runtime']['counts']['specialist_views']==10
    assert value['runtime']['counts']['supported_fresh_forwards']==0
    assert value['runtime']['cleanup_known'] is True
    assert not multiprocessing.active_children()


@pytest.mark.parametrize('guard,value,reason',[('rss_bytes',4*2**30+1,'rss_limit'),
    ('free_bytes',15*2**30-1,'storage_limit'),('output_bytes',512*2**20+1,'output_limit'),
    ('rss_bytes',None,'resource_unknown')])
def test_spawned_worker_resource_stop_and_reap(tmp_path,guard,value,reason):
    panel,_=panel_and_scores()
    def monitor(pid):
        d=healthy_monitor(pid)
        if pid:
            d[guard]=value
        return d
    result=collect_generated(panel,scope_factory=SlowScope,fold_factory=GeneratedFold,
        read_image=fake_image,monitor=monitor,cancelled=lambda:False,output_root=tmp_path/'run')
    assert result['complete'] is False and result['runtime']['stop_reason']==reason
    assert result['runtime']['cleanup_known'] is True
    assert not multiprocessing.active_children()


def test_cancel_after_durable_dispatch_preserves_unknown_and_reaps(tmp_path):
    panel,_=panel_and_scores();root=tmp_path/'run'
    def cancel():
        if not (root/'runtime.json').exists():
            return False
        return any(e['kind']=='scope_image' and e['status']=='reserved'
                   for e in json.loads((root/'runtime.json').read_bytes())['events'])
    value=collect_generated(panel,scope_factory=SlowScope,fold_factory=GeneratedFold,
        read_image=fake_image,monitor=healthy_monitor,cancelled=cancel,output_root=root)
    assert not value['complete'] and value['runtime']['stop_reason']=='cancelled'
    assert any(e['status']=='reserved' and e['kind']=='scope_image' for e in value['runtime']['events'])
    assert value['runtime']['cleanup_known'] is True
    assert not multiprocessing.active_children()


def test_full_generated_producer_chain_and_exact_no_worker_reuse(tmp_path):
    docs,held=full_documents()
    panel=freeze_panel(documents=docs,held_rows=held,selected_u=full_selection(docs),
                       input_sha256s={},generated=True)
    root=tmp_path/'full'
    value=collect_generated(panel,scope_factory=GeneratedScope,fold_factory=GeneratedFold,
        read_image=fake_image,monitor=healthy_monitor,cancelled=lambda:False,output_root=root)
    assert value['complete'] is True
    assert len(value['scores'])==640 and value['runtime']['counts']['image_completed']==640
    assert value['runtime']['counts']['specialist_completed']==60
    assert value['runtime']['counts']['scope_loads']==1
    assert value['runtime']['counts']['fold_loads']==len({r.fold for r in panel.rows if r.scope=='U'})
    scores=tuple(ScoreRow(**r) for r in value['scores'])
    evaluation=evaluate_panel(panel,scores)
    manifest=publish_validation(root,inputs=json.loads(panel.input_json),collection=value,evaluation=evaluation)
    assert len(manifest['output_hashes'])==8
    before={p.name:p.read_bytes() for p in root.iterdir()}
    repeated=collect_generated(panel,scope_factory=forbidden_factory,fold_factory=forbidden_factory,
        read_image=lambda _:pytest.fail('resume image'),monitor=lambda _:pytest.fail('resume monitor'),
        cancelled=lambda:pytest.fail('resume cancel'),output_root=root)
    assert repeated['reused'] is True
    assert before=={p.name:p.read_bytes() for p in root.iterdir()}


@pytest.mark.parametrize('scope,fold',[ (MalformedScope,GeneratedFold),(GeneratedScope,WrongFold)])
def test_completed_invalid_output_retained_as_invalid_not_success(tmp_path,scope,fold):
    panel,_=panel_and_scores()
    value=collect_generated(panel,scope_factory=scope,fold_factory=fold,read_image=fake_image,
        monitor=healthy_monitor,cancelled=lambda:False,output_root=tmp_path/'run')
    assert value['complete'] is False
    assert any(e['status']=='invalid_score' for e in value['runtime']['events'])
    assert value['runtime']['cleanup_known'] is True
    assert not multiprocessing.active_children()


def test_close_failure_is_not_hidden_completion(tmp_path):
    panel,_=panel_and_scores()
    value=collect_generated(panel,scope_factory=BadCloseScope,fold_factory=GeneratedFold,read_image=fake_image,
        monitor=healthy_monitor,cancelled=lambda:False,output_root=tmp_path/'run')
    assert value['complete'] is False
    assert value['runtime']['stop_reason']=='producer_cleanup_unknown'
    assert value['runtime']['counts']['fold_load_attempts']==0
    assert not multiprocessing.active_children()


def test_actual_spawn_outer_deadline_stops_and_reaps(tmp_path):
    panel,_=panel_and_scores(); clock_value=[0.]
    def clock():
        return clock_value[0]
    def monitor(pid):
        if pid:
            clock_value[0]=7201.
        return healthy_monitor(pid)
    value=collect_generated(panel,scope_factory=SlowScope,fold_factory=GeneratedFold,read_image=fake_image,
        monitor=monitor,cancelled=lambda:False,output_root=tmp_path/'run',clock=clock)
    assert not value['complete'] and value['runtime']['stop_reason']=='timeout'
    assert value['runtime']['cleanup_known'] is True
    assert not multiprocessing.active_children()


def test_stdlib_sampler_observes_parent_tree_and_unknown_refuses(tmp_path,monkeypatch):
    import os
    sample=sample_resources(os.getpid(),tmp_path)
    assert type(sample['rss_bytes']) is int and sample['rss_bytes']>0
    assert type(sample['free_bytes']) is int and sample['free_bytes']>0
    assert sample['output_bytes']==0
    monkeypatch.setattr('subprocess.run',lambda *a,**k: (_ for _ in ()).throw(OSError('unsupported')))
    assert sample_resources(os.getpid(),tmp_path)['rss_bytes'] is None


def test_session_cleanup_join_windows_fit_absolute_deadline():
    from types import SimpleNamespace
    from leaflab.selective.validation_runner import _Session
    elapsed=[0.];joins=[]
    class Process:
        pid=987
        def is_alive(self):return elapsed[0]<.3
        def join(self,timeout):joins.append(timeout);elapsed[0]+=timeout
        def terminate(self):pass
        def kill(self):pass
        def close(self):pass
    pipe=SimpleNamespace(send=lambda x:None,poll=lambda:False,close=lambda:None)
    session=_Session.__new__(_Session)
    session.closed=False;session.started=True;session.process=Process();session.parent=session.child=pipe
    session.clock=lambda:elapsed[0];session.load_attempt_id=0;session.load_kind='scope_load';session.fold=None
    session.journal=SimpleNamespace(runtime={'cleanup_known':True},save=lambda:None)
    session.close(cleanup_deadline=.3)
    assert sum(joins)<=.3 and elapsed[0]<=.3
