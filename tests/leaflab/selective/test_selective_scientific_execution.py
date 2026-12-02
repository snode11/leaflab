"""Scalar authorities and real process lifecycle only; no native producers."""
from copy import deepcopy
import json
import multiprocessing
import os
from pathlib import Path
import time

import pytest

from tests.leaflab.selective.test_selective_native_inputs import native_tree
from leaflab.inference.contracts import canonical
from leaflab.selective.native_inputs import prepare_native_inputs, write_preparation
from leaflab.selective.validation_inputs import sha, decode, LIMITS
from leaflab.selective import scientific_execution as science
from leaflab.selective import validation_runner as runner
from tests.leaflab.selective.test_selective_native_compatibility import (
    FakeScope,FakeFold,WrongFold,FailingScope,FailedImageScope,FailedPredictFold)
from tests.leaflab._support.selective_validation_generated import healthy_monitor


def forbidden(*args, **kwargs):
    raise AssertionError('forbidden execution or asset access')


def scalar_publication(native_tree,tmp_path,monkeypatch):
    """Real eight-file/final-write boundary; scalar analysis is NOT a result."""
    from types import SimpleNamespace
    from leaflab.selective.validation_inputs import ScoreRow,cached_identity
    from leaflab.selective.validation_outputs import encoded,jsonl,NAMES,write_blob
    from tests.leaflab.selective.test_selective_validation_outputs import collection
    p,record=issued_fixture(native_tree,tmp_path)
    _,inputs=science.load_scientific_inputs(record)
    held={r['image_id']:r for r in inputs['held_rows']};scores=[]
    scope=canonical(FakeScope(science.producer_specs(record,record['output_root'])['scope']).identity())
    for row in p.panel.rows:
        if row.scope=='S':
            value=held[row.sample_id]
            small={k:inputs[k] for k in ('held_stream_sha256s','fold_checkpoint_pins','producer_source_sha256s')}
            small['held_rows']=[value]
            identity=cached_identity(SimpleNamespace(input_json=canonical(small)),row)
        else:
            value=dict(probabilities=[.5,.25,.25],predicted_label='early_blight')
            identity=canonical(next(b['metadata'] for b in record['fold_bindings'] if b['fold']==row.fold))
        scores.append(ScoreRow(row.sample_id,'success','success',tuple([1.]*10),
            tuple(value['probabilities']),value['predicted_label'],scope,identity))
    c=collection(p.panel,scores);root=Path(record['output_root']);root.mkdir(mode=0o700)
    c['runtime']['scientific_release']=record
    c['runtime']['execution_reservation']=dict(parent_pid=os.getpid(),status='reserved',
        started_monotonic=100.,release_sha256=sha(canonical(record).encode()))
    raw={n:encoded(dict(scalar_probe=True)) for n in NAMES[:-1]}
    raw.update({'inputs.json':encoded(inputs),'runtime.json':encoded(c['runtime']),
        'scores.jsonl':jsonl(c['scores']),'arrivals.jsonl':jsonl(c['arrivals']),
        'metrics.csv':b'scalar_probe\ntrue\n'})
    for name,value in raw.items():write_blob(root/name,value)
    draft=dict(schema_version=1,artifact_kind='transductive-selective-diagnostic',complete=True,
        verification=inputs['verification'],input_sha256=sha(raw['inputs.json']),policy_activation=False,
        output_hashes={n:sha(v) for n,v in raw.items()},output_bytes={n:len(v) for n,v in raw.items()})
    terminal=dict(job_pid=123,pgid=123,job_exitcode=0,group_cleanup_confirmed=True,wall_seconds=1.)
    monkeypatch.setattr(runner,'NATIVE_RELEASES',(canonical(record),))
    return record,root,draft,terminal


def terminal_observation(record,root,*,start=99.,end=102.):
    runtime=decode((root/'runtime.json').read_bytes())
    return dict(schema_version=1,artifact_kind='selective-scientific-terminal-observation',
        operator=record['operator'],release_sha256=sha(canonical(record).encode()),
        preparation_root=record['preparation_root'],output_root=str(root),
        manifest_sha256=sha((root/'manifest.json').read_bytes()),
        invocation_parent_pid=runtime['execution_reservation']['parent_pid'],
        job_pid=runtime['supervision']['job_pid'],pgid=runtime['supervision']['pgid'],
        clock='same-host-monotonic',observed_started_monotonic=start,
        observed_finished_monotonic=end,exit_code=0,cleanup_confirmed=True)


@pytest.mark.parametrize('failure',['late','exception'])
def test_i1_post_write_failure_never_admits_retained_bytes(native_tree,tmp_path,monkeypatch,failure):
    record,root,draft,terminal=scalar_publication(native_tree,tmp_path,monkeypatch)
    now=[101.];real_write=science.write_blob
    def post_write(path,raw):
        real_write(path,raw)
        if path.name=='manifest.json':
            if failure=='late':now[0]=7301.
            else:raise OSError('post-write scalar failure')
    monkeypatch.setattr(science,'write_blob',post_write)
    with pytest.raises((ValueError,OSError)):
        science.finalize_scientific_publication(record,draft,terminal,7300.,lambda:now[0])
    before={p.name:p.read_bytes() for p in root.iterdir()}
    assert len(before)==9
    with pytest.raises(ValueError):science._completed_evidence(record,root)
    assert runner.main(['run','--request',record['preparation_root'],'--output',str(root)])!=0
    monkeypatch.setattr(runner,'NATIVE_RELEASES',())
    result=science.verify_scientific(Path(record['preparation_root']),root)
    assert result['byte_provenance_valid'] is True and result['bounded_scientific_completion'] is False
    assert runner.main(['verify','--request',record['preparation_root'],'--output',str(root)])!=0
    assert before=={p.name:p.read_bytes() for p in root.iterdir()}


def test_i1_positive_observation_zero_call_reuse_and_retired_audit(native_tree,tmp_path,monkeypatch):
    record,root,draft,terminal=scalar_publication(native_tree,tmp_path,monkeypatch)
    manifest=science.finalize_scientific_publication(record,draft,terminal,7300.,lambda:101.)
    assert manifest['execution_verification']=='native-produced-unadmitted'
    # Preserve the exact original shape (23 keys in the existing source).
    assert set(record)==science.RELEASE_FIELDS
    observation=terminal_observation(record,root)
    before={p.name:p.read_bytes() for p in root.iterdir()}
    monkeypatch.setattr(runner,'NATIVE_RELEASES',(canonical(record),canonical(observation)))
    monkeypatch.setattr('leaflab.selective.evaluation.evaluate_panel',forbidden)
    result=science.dispatch_scientific(record,job_target=forbidden,monitor=forbidden)
    assert result['reused'] and result['bounded_scientific_completion']
    monkeypatch.setattr(runner,'NATIVE_RELEASES',(canonical(observation),))
    with pytest.raises(ValueError):runner.native_release(Path(record['preparation_root']),root)
    result=science.verify_scientific(Path(record['preparation_root']),root)
    assert result['bounded_scientific_completion'] and result['execution_permission'] is False
    assert runner.main(['verify','--request',record['preparation_root'],'--output',str(root)])==0
    assert before=={p.name:p.read_bytes() for p in root.iterdir()}
    monkeypatch.setattr(science,'load_scientific_inputs',forbidden)
    assert runner.main(['check','--request',record['preparation_root']])!=0
    assert runner.main(['run','--request',record['preparation_root'],'--output',str(root)])!=0


@pytest.mark.parametrize('mutation',['missing','exit','cleanup','manifest','release','root','parent','job',
    'start','end','duration','nonfinite','bool_pid','unknown','duplicate','conflict'])
def test_i1_observation_must_be_exact_positive_and_enclosing(native_tree,tmp_path,monkeypatch,mutation):
    record,root,draft,terminal=scalar_publication(native_tree,tmp_path,monkeypatch)
    science.finalize_scientific_publication(record,draft,terminal,7300.,lambda:101.)
    observation=terminal_observation(record,root)
    changes={'exit':('exit_code',1),'cleanup':('cleanup_confirmed',False),
        'manifest':('manifest_sha256','0'*64),'release':('release_sha256','0'*64),
        'root':('output_root',str(tmp_path/'other')),'parent':('invocation_parent_pid',1),
        'job':('job_pid',124),'start':('observed_started_monotonic',100.5),
        'end':('observed_finished_monotonic',100.5),'duration':('observed_finished_monotonic',7300.),
        'nonfinite':('observed_finished_monotonic',float('inf')),'bool_pid':('job_pid',True),
        'unknown':('extra','unbound')}
    if mutation in changes:observation[changes[mutation][0]]=changes[mutation][1]
    if mutation=='job':observation['pgid']=observation['job_pid']
    # JSON with nonfinite numbers is intentionally noncanonical/invalid.
    raw=json.dumps(observation,sort_keys=True,separators=(',',':')) if mutation=='nonfinite' else canonical(observation)
    entries=() if mutation=='missing' else (raw,)
    if mutation=='duplicate':entries=(raw,raw)
    if mutation=='conflict':entries=(raw,canonical(dict(observation,exit_code=1)))
    monkeypatch.setattr(runner,'NATIVE_RELEASES',entries)
    before={p.name:p.read_bytes() for p in root.iterdir()}
    with pytest.raises(ValueError):science._completed_evidence(record,root)
    assert runner.main(['verify','--request',record['preparation_root'],'--output',str(root)])!=0
    assert before=={p.name:p.read_bytes() for p in root.iterdir()}


def issued_fixture(native_tree, tmp_path):
    tmp_path.mkdir(parents=True,exist_ok=True)
    for name in science.ORIGINAL_CODE:
        path=native_tree/'experiments/leaf_reference'/name
        if not path.exists():path.write_bytes(b'# scalar original source fixture\n')
    p = prepare_native_inputs(native_tree)
    root = tmp_path/'panel'; write_preparation(root, p)
    inputs = decode(p.panel.input_json); b = decode(p.bindings_json)
    record = dict(schema_version=1, release_id='generated-science', operator='generated-owner',
        preparation_root=str(root), legacy_root=str(native_tree), output_root=str(tmp_path/'run'),
        preparation_input_sha256=p.input_sha256,
        preparation_files={name:dict(sha256=sha((root/name).read_bytes()), bytes=(root/name).stat().st_size)
                           for name in ('inputs.json','bindings.json','manifest.json')},
        small_input_sha256s=inputs['input_sha256s'], producer_source_sha256s=inputs['producer_source_sha256s'],
        held_stream_sha256s=inputs['held_stream_sha256s'], fold_receipt_sha256s=inputs['fold_receipt_sha256s'],
        fold_checkpoint_pins=inputs['fold_checkpoint_pins'], scope_pins=b['scope'], fold_bindings=b['folds'],
        runtime=b['runtime'], bank=inputs['bank'], panel_sha256=sha(canonical(inputs['panel']).encode()),
        selection_sha256=sha(canonical(inputs['selection']).encode()),
        execution_source_sha256s=science.execution_source_sha256s(native_tree),
        source_identity_schemes=science.source_identity_schemes(), limits=dict(LIMITS),
        workload=dict(scope_loads=1,text_encodes=10,image_calls=640,fold_loads=3,
                      specialist_calls=60,specialist_views=600,supported_fresh_forwards=0))
    return p, record


def test_gate_default_precedes_input_reads(tmp_path, monkeypatch):
    monkeypatch.setattr(science,'load_scientific_inputs',forbidden)
    assert runner.NATIVE_RELEASES == ()
    assert runner.main(['run','--request',str(tmp_path/'panel'),'--output',str(tmp_path/'run')]) == 3
    assert not (tmp_path/'run').exists()
    assert runner.main(['check','--request',str(tmp_path/'panel')]) == 3
    assert runner.main(['--help']) == 0
    with pytest.raises(ValueError): runner.native_release()


def test_gate_exact_record_and_roots(native_tree,tmp_path,monkeypatch):
    _, record=issued_fixture(native_tree,tmp_path)
    monkeypatch.setattr(runner,'NATIVE_RELEASES',(canonical(record),))
    assert runner.native_release(Path(record['preparation_root']),Path(record['output_root'])) == record
    with pytest.raises(ValueError):runner.native_release(Path(record['preparation_root']),tmp_path/'other')
    for key,value in [('operator',''),('schema_version',True),('limits',dict(LIMITS,total_seconds=7201)),
                      ('execution_source_sha256s',{})]:
        bad=dict(record);bad[key]=value
        monkeypatch.setattr(runner,'NATIVE_RELEASES',(canonical(bad),))
        with pytest.raises(ValueError):runner.native_release(Path(record['preparation_root']))


def test_only_one_simple_release_literal_is_normalized():
    raw=b'NATIVE_RELEASES = ()\ndef work():return 1\n'
    issued=raw.replace(b'NATIVE_RELEASES = ()',b'NATIVE_RELEASES = (\'{"operator":"test"}\',)')
    assert science.normalized_scientific_runner_sha256(raw)==science.normalized_scientific_runner_sha256(issued)
    assert science.normalized_scientific_runner_sha256(raw)!=science.normalized_scientific_runner_sha256(
        raw.replace(b'return 1',b'return 2'))
    for bad in (b'NATIVE_RELEASES=tuple()',b'NATIVE_RELEASES=()\nNATIVE_RELEASES=()',
                b'x=NATIVE_RELEASES=()',b'NATIVE_RELEASES=("not JSON",)'):
        with pytest.raises(ValueError):science.normalized_scientific_runner_sha256(bad)


def test_frozen_history_and_full_current_execution_are_distinct(native_tree,tmp_path):
    original, record=issued_fixture(native_tree,tmp_path)
    root=Path(record['preparation_root'])
    # A historical connector version is provenance, not a current executable pin.
    inputs=decode((root/'inputs.json').read_bytes())
    inputs['runner_source_sha256s']['validation_runner.py']='0'*64
    frozen=canonical(inputs)
    from leaflab.selective.native_inputs import NativePreparation
    from leaflab.selective.validation_outputs import _panel
    historical=NativePreparation(_panel(inputs),original.bindings_json,original.image_root,
        original.compatibility_ids,sha((frozen+'\n'+original.bindings_json).encode()))
    other=tmp_path/'history';write_preparation(other,historical)
    record['preparation_root']=str(other);record['preparation_input_sha256']=historical.input_sha256
    record['preparation_files']={name:dict(sha256=sha((other/name).read_bytes()),bytes=(other/name).stat().st_size)
                               for name in ('inputs.json','bindings.json','manifest.json')}
    before={p.name:p.read_bytes() for p in other.iterdir()}
    p, execution=science.load_scientific_inputs(record)
    assert p==historical and len(p.panel.rows)==640
    assert execution['verification']=='native-not-released'
    assert execution['held_rows']==inputs['held_rows'] and execution['panel']==inputs['panel']
    assert execution['runner_source_sha256s']==record['execution_source_sha256s']
    assert before=={p.name:p.read_bytes() for p in other.iterdir()}


@pytest.mark.parametrize('field',['runtime','bank','selection_sha256','producer_source_sha256s',
                                  'held_stream_sha256s','scope_pins','fold_bindings'])
def test_release_cannot_relax_frozen_authority(native_tree,tmp_path,field):
    _, record=issued_fixture(native_tree,tmp_path)
    record[field]={} if type(record[field]) is dict else [] if type(record[field]) is list else '0'*64
    with pytest.raises(ValueError):science.load_scientific_inputs(record)


def test_explicit_required_source_map_is_not_caller_selected(native_tree,tmp_path):
    _, record=issued_fixture(native_tree,tmp_path)
    record['execution_source_sha256s'].pop('src/leaflab/storage/files.py')
    with pytest.raises(ValueError):science.load_scientific_inputs(record)


def scientific_collect(native_tree,tmp_path,**kwargs):
    p,record=issued_fixture(native_tree,tmp_path)
    _,inputs=science.load_scientific_inputs(record)
    result=science.collect_scientific(p,inputs,record,scope_factory=kwargs.pop('scope_factory',FakeScope),
        fold_factory=kwargs.pop('fold_factory',FakeFold),read_image=lambda row:row.sample_id.encode(),
        monitor=healthy_monitor,cancelled=lambda:False,clock=__import__('time').monotonic,
        deadline=__import__('time').monotonic()+7200,**kwargs)
    return p,record,result


def test_full_640_native_identity_collector_generated_boundaries(native_tree,tmp_path):
    p,record,c=scientific_collect(native_tree,tmp_path)
    assert c['complete'] is True and len(c['scores'])==len(c['arrivals'])==640
    counts=c['runtime']['counts']
    assert counts['scope_loads']==1 and counts['text_encodes']==10 and counts['image_completed']==640
    assert counts['fold_loads']==3 and counts['specialist_completed']==60 and counts['specialist_views']==600
    assert counts['supported_fresh_forwards']==0 and counts['unknown_attempts']==0
    assert all(x['true_label'] is None for x in c['arrivals'] if x['scope']=='U')
    assert [x['fold'] for x in c['runtime']['cleanup_events']]==[None,0,1,2]
    assert all(x['producer_close_acknowledged'] and x['worker_reaped'] for x in c['runtime']['cleanup_events'])
    assert c['runtime']['scientific_release']==record
    from leaflab.selective.validation_outputs import _validate_collection,_panel
    _validate_collection(_panel(decode((Path(record['output_root'])/'inputs.json').read_bytes())),c)
    for score,row in zip(c['scores'],p.panel.rows):
        if row.scope=='S':
            held=next(x for x in decode(p.panel.input_json)['held_rows'] if x['image_id']==row.sample_id)
            assert list(score['probabilities'])==held['probabilities']


@pytest.mark.parametrize('scope,fold,complete,reason',[
    (FakeScope,WrongFold,False,'worker_exit'),(FailingScope,FakeFold,False,'worker_exit'),
    (FailedImageScope,FakeFold,True,None),(FakeScope,FailedPredictFold,True,None)])
def test_native_failures_retained_without_retry(native_tree,tmp_path,scope,fold,complete,reason):
    _,record,c=scientific_collect(native_tree,tmp_path,scope_factory=scope,fold_factory=fold)
    assert c['complete'] is complete and c['runtime']['stop_reason']==reason
    counts=c['runtime']['counts']
    if scope is FailedImageScope:assert counts['image_failed']==640 and counts['specialist_completed']==60
    if fold is FailedPredictFold:assert counts['specialist_failed']==60 and counts['image_completed']==640
    assert b'secret' not in b''.join(x.read_bytes() for x in Path(record['output_root']).iterdir())


def test_scientific_constructor_has_separate_exact_gate(native_tree,tmp_path,monkeypatch):
    _,record=issued_fixture(native_tree,tmp_path)
    spec=science.producer_specs(record,record['output_root'])['folds'][0]
    with pytest.raises(ValueError):science.FoldScientificSession(spec)
    monkeypatch.setattr(runner,'NATIVE_RELEASES',(canonical(record),))
    assert science.FoldScientificSession(spec).spec==spec
    bad=deepcopy(spec);bad['binding']['metadata']['model_seed']=0
    with pytest.raises(ValueError):science.FoldScientificSession(bad)
    with pytest.raises(ValueError):science.FoldScientificSession(dict(spec,journal_root='unbound-root'))
    from leaflab.selective.native_compatibility import COMPATIBILITY_ADMISSIONS
    assert COMPATIBILITY_ADMISSIONS==()
    _, record=issued_fixture(native_tree,tmp_path/'second')
    record['execution_source_sha256s']['src/leaflab/selective/evaluation.py']='0'*64
    with pytest.raises(ValueError):science.load_scientific_inputs(record)


def generated_scientific_job(pipe,record,started,deadline,reservation):
    # Only the heavy scalar producer and its fixture asset pins are substituted.
    import leaflab.selective.native_inputs as module
    import sys,socket
    assert not any(name.split('.')[0] in {'torch','torchvision','open_clip','PIL','numpy'} for name in sys.modules)
    socket.create_connection=forbidden
    module.scope_pins=lambda root:record['scope_pins']
    science.scientific_job(pipe,record,started,deadline,reservation,
        factories=dict(scope=FakeScope,fold=FakeFold,read_image=lambda row:row.sample_id.encode(),
                       monitor=healthy_monitor))


def slow_job(pipe,record,started,deadline,reservation):
    science.establish_job(pipe,reservation)
    from leaflab.selective.validation_outputs import checkpoint,encoded
    runtime=dict(execution_reservation=reservation,phase=record['release_id'])
    checkpoint(Path(record['output_root']),'runtime.json',encoded(runtime))
    time.sleep(30)


def no_group_job(pipe,record,started,deadline,reservation):
    pipe.send(('group',dict(pid=os.getpid(),pgid=os.getpgrp())))
    time.sleep(30)


def escaped_child_job(pipe,record,started,deadline,reservation):
    science.establish_job(pipe,reservation)
    pid=os.fork()
    if pid==0:
        os.setsid();time.sleep(.5);os._exit(0)
    time.sleep(30)


def test_whole_job_complete_parent_manifest_and_zero_call_reuse(native_tree,tmp_path,monkeypatch):
    _,record=issued_fixture(native_tree,tmp_path)
    monkeypatch.setattr(runner,'NATIVE_RELEASES',(canonical(record),))
    result=science.dispatch_scientific(record,job_target=generated_scientific_job,monitor=healthy_monitor)
    assert result['complete'] is True
    root=Path(record['output_root']);before={p.name:p.read_bytes() for p in root.iterdir()}
    manifest=decode(before['manifest.json']);runtime=decode(before['runtime.json'])
    assert len(before)==9 and manifest['scientific_execution'] is True
    assert manifest['verification']=='native-not-released'
    assert manifest['execution_verification']=='native-produced-unadmitted'
    assert runtime['execution_reservation']['status']=='produced'
    assert runtime['supervision']['group_cleanup_confirmed'] is True
    assert runtime['supervision']['job_exitcode']==0 and runtime['supervision']['job_pid']>0
    assert runtime['supervision']['job_pid']==runtime['supervision']['pgid']
    assert 0<=runtime['supervision']['wall_seconds']<7200
    assert runtime['supervision']['wall_measurement']=='through-terminal-checkpoint-before-final-manifest'
    assert result['outer_wall_seconds']>=runtime['supervision']['wall_seconds']
    assert result['invocation_success'] is True and result['data_complete'] is True
    assert result['bounded_scientific_completion'] is False and result['terminal_observation_required'] is True
    assert set(runtime['analysis_timing'])=={'evaluation_seconds','reconstruction_and_writes_seconds'}
    observation=terminal_observation(record,root,
        start=runtime['execution_reservation']['started_monotonic']-.001,end=time.monotonic())
    monkeypatch.setattr(runner,'NATIVE_RELEASES',(canonical(record),canonical(observation)))
    monkeypatch.setattr('leaflab.selective.evaluation.evaluate_panel',forbidden)
    assert science.dispatch_scientific(record,job_target=forbidden,monitor=forbidden)['reused'] is True
    monkeypatch.setattr(runner,'NATIVE_RELEASES',(canonical(observation),))
    assert science.verify_scientific(Path(record['preparation_root']),root)['execution_permission'] is False
    assert before=={p.name:p.read_bytes() for p in root.iterdir()}
    from leaflab.selective.validation_outputs import encoded,jsonl
    for mutation in ('arrival','runtime','release','score'):
        changed_manifest=deepcopy(manifest)
        if mutation=='arrival':
            name='arrivals.jsonl';rows=[decode(line) for line in before[name].splitlines()]
            next(r for r in rows if r['fold']==0)['fold']=False;raw=jsonl(rows)
        elif mutation=='score':
            name='scores.jsonl';rows=[decode(line) for line in before[name].splitlines()]
            rows[0]['specialist_identity_json']=canonical(dict(unbound='changed'));raw=jsonl(rows)
        else:
            name='runtime.json';value=decode(before[name])
            if mutation=='runtime':value['supervision']['group_cleanup_confirmed']=False
            else:value['scientific_release']['operator']='substituted'
            raw=encoded(value)
        (root/name).write_bytes(raw)
        changed_manifest['output_hashes'][name]=sha(raw);changed_manifest['output_bytes'][name]=len(raw)
        (root/'manifest.json').write_bytes(encoded(changed_manifest))
        changed={p.name:p.read_bytes() for p in root.iterdir()}
        with pytest.raises(ValueError):science.verify_scientific(Path(record['preparation_root']),root)
        assert changed=={p.name:p.read_bytes() for p in root.iterdir()}
        # Restore only this generated fixture, not any retained project output.
        (root/name).write_bytes(before[name]);(root/'manifest.json').write_bytes(before['manifest.json'])
    assert not multiprocessing.active_children()


@pytest.mark.parametrize('phase',['preflight','collection','evaluation','publication'])
def test_outer_job_deadline_covers_all_phases_and_preserves_partial(native_tree,tmp_path,monkeypatch,phase):
    _,record=issued_fixture(native_tree,tmp_path);record['release_id']=phase
    monkeypatch.setattr(runner,'NATIVE_RELEASES',(canonical(record),))
    result=science.dispatch_scientific(record,job_target=slow_job,monitor=healthy_monitor,
                                     started_monotonic=time.monotonic()-7194)
    root=Path(record['output_root'])
    assert result['complete'] is False and result['stop_reason']=='timeout'
    assert not (root/'manifest.json').exists() and set(p.name for p in root.iterdir())=={'runtime.json'}
    runtime=decode((root/'runtime.json').read_bytes())
    assert runtime['execution_reservation']['status']=='unknown'
    assert runtime['supervision']['group_cleanup_confirmed'] is True
    before={p.name:p.read_bytes() for p in root.iterdir()}
    with pytest.raises(ValueError):science.dispatch_scientific(record,job_target=forbidden)
    assert before=={p.name:p.read_bytes() for p in root.iterdir()}
    assert not multiprocessing.active_children()


def test_wrong_process_group_never_authorizes_descendants(native_tree,tmp_path,monkeypatch):
    _,record=issued_fixture(native_tree,tmp_path)
    monkeypatch.setattr(runner,'NATIVE_RELEASES',(canonical(record),))
    result=science.dispatch_scientific(record,job_target=no_group_job,monitor=healthy_monitor)
    assert not result['complete'] and result['stop_reason']=='job_group_identity'
    assert not (Path(record['output_root'])/'manifest.json').exists()
    assert not multiprocessing.active_children()


def test_escaped_group_refuses_but_still_reaps_the_owned_job(native_tree,tmp_path,monkeypatch):
    _,record=issued_fixture(native_tree,tmp_path)
    monkeypatch.setattr(runner,'NATIVE_RELEASES',(canonical(record),))
    result=science.dispatch_scientific(record,job_target=escaped_child_job,monitor=healthy_monitor)
    try:
        assert result['complete'] is False
        assert not multiprocessing.active_children()
        assert not (Path(record['output_root'])/'manifest.json').exists()
    finally:
        # Only this test's stdlib child; never any project/native process.
        for child in multiprocessing.active_children():
            child.terminate();child.join(1)


def test_final_parent_publication_has_interruptible_absolute_budget(tmp_path):
    root=tmp_path/'budget';root.mkdir(mode=0o700)
    before=time.monotonic()
    with pytest.raises(TimeoutError):
        with science.publication_budget(before+.05):
            time.sleep(2)
            (root/'manifest.json').write_text('must not happen')
    assert time.monotonic()-before<.5 and not (root/'manifest.json').exists()


def test_required_sources_include_original_recipe_helpers():
    schemes=science.source_identity_schemes()
    assert set(science.REQUIRED_CODE)<=set(schemes)
    for name in ('models.py','regions.py','transforms.py','automatic_train.py','investigator_train.py','automatic.py'):
        assert 'legacy/experiments/leaf_reference/'+name in schemes
    assert schemes['src/leaflab/selective/validation_runner.py']==science.RUNNER_SCHEME
    assert schemes['src/leaflab/selective/native_compatibility.py']=='raw-sha256'


def test_reserved_root_is_durable_before_job_start(native_tree,tmp_path,monkeypatch):
    _,record=issued_fixture(native_tree,tmp_path)
    monkeypatch.setattr(runner,'NATIVE_RELEASES',(canonical(record),))
    original=multiprocessing.get_context('spawn').Process
    def process(*args,**kwargs):
        runtime=decode((Path(record['output_root'])/'runtime.json').read_bytes())
        reservation=runtime['execution_reservation']
        assert reservation['status']=='reserved' and reservation['parent_pid']==os.getpid()
        assert reservation['release_sha256']==sha(canonical(record).encode())
        return original(*args,**kwargs)
    monkeypatch.setattr(multiprocessing.context.SpawnContext,'Process',staticmethod(process))
    result=science.dispatch_scientific(record,job_target=no_group_job,monitor=healthy_monitor)
    assert not result['complete']


@pytest.mark.parametrize('field,value,reason',[
    ('rss_bytes',4*2**30+1,'rss_limit'),('free_bytes',15*2**30-1,'storage_limit'),
    ('output_bytes',512*2**20+1,'output_limit'),('rss_bytes',None,'resource_unknown')])
def test_outer_job_resources_stop_before_more_work(native_tree,tmp_path,monkeypatch,field,value,reason):
    _,record=issued_fixture(native_tree,tmp_path)
    monkeypatch.setattr(runner,'NATIVE_RELEASES',(canonical(record),))
    def monitor(pid):
        sample=healthy_monitor(pid)
        if pid:sample[field]=value
        return sample
    result=science.dispatch_scientific(record,job_target=slow_job,monitor=monitor)
    assert result['stop_reason']==reason and result['supervision']['group_cleanup_confirmed'] is True
    assert not (Path(record['output_root'])/'manifest.json').exists()
    assert not multiprocessing.active_children()


def test_cancelled_whole_job_stops_and_retains_reservation(native_tree,tmp_path,monkeypatch):
    _,record=issued_fixture(native_tree,tmp_path)
    monkeypatch.setattr(runner,'NATIVE_RELEASES',(canonical(record),))
    root=Path(record['output_root'])
    result=science.dispatch_scientific(record,job_target=slow_job,monitor=healthy_monitor,
        cancelled=lambda:root.exists() and 'phase' in decode((root/'runtime.json').read_bytes()))
    assert result['stop_reason']=='cancelled' and result['supervision']['group_cleanup_confirmed'] is True
    assert not (root/'manifest.json').exists() and not multiprocessing.active_children()


def test_sampler_repair_parent_unknown_sample_retained_without_start(native_tree,tmp_path,monkeypatch):
    _,record=issued_fixture(native_tree,tmp_path)
    monkeypatch.setattr(runner,'NATIVE_RELEASES',(canonical(record),))
    sample=dict(rss_bytes=None,free_bytes=20*2**30,output_bytes=1)
    result=science.dispatch_scientific(record,job_target=forbidden,monitor=lambda _:sample)
    receipt=dict(source='monitor',sample=sample,unknown_components=['rss_bytes'])
    assert result['stop_reason']=='resource_unknown' and result['invocation_success'] is False
    assert result['supervision']['resource_failure']==receipt
    root=Path(record['output_root']);runtime=decode((root/'runtime.json').read_bytes())
    assert runtime['supervision']['resource_failure']==receipt
    assert runtime['execution_reservation']['status']=='unknown'
    assert {p.name for p in root.iterdir()}=={'runtime.json'}
    assert result['supervision']['job_pid'] is None and not multiprocessing.active_children()


def test_scientific_module_lazy_imports_and_empty_retired_registries():
    import ast
    forbidden_roots={'torch','torchvision','open_clip','PIL','numpy','httpx','requests','socket'}
    for module in (science,runner):
        tree=ast.parse(Path(module.__file__).read_bytes())
        for node in tree.body:
            if isinstance(node,ast.Import):assert not {a.name.split('.')[0] for a in node.names}&forbidden_roots
            if isinstance(node,ast.ImportFrom):assert (node.module or '').split('.')[0] not in forbidden_roots
    assert runner.NATIVE_RELEASES==()


def test_partial_parent_finalization_is_not_complete_or_reusable(native_tree,tmp_path,monkeypatch):
    _,record=issued_fixture(native_tree,tmp_path)
    p,inputs=science.load_scientific_inputs(record)
    c=science.collect_scientific(p,inputs,record,scope_factory=forbidden,fold_factory=forbidden,
        read_image=forbidden,monitor=healthy_monitor,cancelled=lambda:True,clock=time.monotonic,
        deadline=time.monotonic()+7195)
    c['runtime']['execution_reservation']=dict(parent_pid=os.getpid(),status='reserved',
        started_monotonic=time.monotonic(),release_sha256=sha(canonical(record).encode()))
    from leaflab.selective.validation_outputs import publish_validation
    draft=publish_validation(Path(record['output_root']),inputs=inputs,collection=c,evaluation=None,defer_manifest=True)
    terminal=dict(group_cleanup_confirmed=True,job_exitcode=0,job_pid=123,pgid=123,wall_seconds=0.)
    monkeypatch.setattr(runner,'NATIVE_RELEASES',(canonical(record),))
    manifest=science.finalize_scientific_publication(record,draft,terminal,time.monotonic()+5,time.monotonic)
    assert manifest['complete'] is False and manifest['execution_verification']=='native-issued-partial'
    runtime=decode((Path(record['output_root'])/'runtime.json').read_bytes())
    assert runtime['execution_reservation']['status']=='partial'
    assert runtime['supervision']['wall_measurement']=='through-terminal-checkpoint-before-final-manifest'
    with pytest.raises(ValueError):science.verify_scientific(Path(record['preparation_root']),Path(record['output_root']))


@pytest.mark.parametrize('contradiction',['bytes','symlink','missing'])
def test_actual_default_reader_provenance_failure_is_partial(native_tree,tmp_path,contradiction):
    from leaflab.selective.native_inputs import _read,_path
    p,record=issued_fixture(native_tree,tmp_path)
    _,inputs=science.load_scientific_inputs(record)
    row=p.panel.rows[0];path=_path(Path(p.image_root),row.image_relative_path)
    if contradiction=='bytes':path.write_bytes(b'changed authorized bytes')
    elif contradiction=='symlink':
        replacement=tmp_path/'replacement';replacement.write_bytes(row.sample_id.encode())
        path.unlink();path.symlink_to(replacement)
    else:path.unlink()
    # Exact current scientific_job default-reader expression/dependency boundary.
    def default_reader(item):
        return _read(_path(Path(p.image_root),item.image_relative_path),32*2**20,item.image_sha256)
    c=science.collect_scientific(p,inputs,record,scope_factory=FakeScope,fold_factory=FakeFold,
        read_image=default_reader,monitor=healthy_monitor,cancelled=lambda:False,
        clock=time.monotonic,deadline=time.monotonic()+7195)
    assert c['complete'] is False and c['runtime']['stop_reason']=='integrity_or_worker_failure'
    counts=c['runtime']['counts']
    assert counts['scope_loads']==1 and counts['text_encodes']==10
    assert counts['image_attempts']==0 and counts['fold_load_attempts']==0
    assert all(a['scope_status']=='not_attempted' for a in c['arrivals'])
    assert not multiprocessing.active_children()
