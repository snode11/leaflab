from dataclasses import asdict,replace
import json
import pytest
from tests.leaflab._support.selective_validation_generated import panel_and_scores
from leaflab.selective.evaluation import evaluate_panel
from leaflab.selective.validation_outputs import Journal, publish_validation, reuse_validation


def collection(panel,scores):
    from leaflab.selective.validation_runner import _counts
    events=[]
    def add(kind,sample=None,count=1,fold=None):
        events.append(dict(attempt_id=len(events),kind=kind,sample_id=sample,count=count,
                           status='success',elapsed_seconds=None))
        if kind in ('scope_load','fold_load'):
            events[-1]['fold']=fold
    add('scope_load');add('scope_text',count=10)
    for r in panel.rows:
        add('scope_image',r.sample_id)
    for fold in sorted({r.fold for r in panel.rows if r.scope=='U'}):
        add('fold_load',fold=fold)
        for r in panel.rows:
            if r.scope=='U' and r.fold==fold:
                add('specialist',r.sample_id)
    return dict(scores=[asdict(r) for r in scores],arrivals=[dict(sample_id=r.sample_id,
        scope=r.scope,source_id=r.source_id,component_id=r.component_id,fold=r.fold,
        original_group_id=r.original_group_id,true_label=r.true_label,scope_reason=r.scope_reason,
        scope_status='success',specialist_status='success') for r in panel.rows],
        runtime={'complete':True,'events':events,'counts':_counts(events),'cleanup_known':True,
                 'stop_reason':None,'cleanup_events':[
                     dict(pid=100+i,load_attempt_id=e['attempt_id'],kind=e['kind'],fold=e['fold'],
                          worker_reaped=True,producer_close_acknowledged=True)
                     for i,e in enumerate(events) if e['kind'] in ('scope_load','fold_load')]},complete=True)


@pytest.mark.parametrize('mutation',['mismatched_attempt','duplicate_attempt','wrong_kind','wrong_fold'])
def test_cleanup_acknowledgment_bound_to_exact_load(tmp_path,mutation):
    panel,scores=panel_and_scores(); c=collection(panel,scores)
    cleanup=c['runtime']['cleanup_events']
    if mutation=='mismatched_attempt':
        cleanup[0]['load_attempt_id']=999
    elif mutation=='duplicate_attempt':
        cleanup[1]['load_attempt_id']=cleanup[0]['load_attempt_id']
    elif mutation=='wrong_kind':
        cleanup[0]['kind']='fold_load'
    else:
        cleanup[1]['fold']=(cleanup[1]['fold']+1)%3
    with pytest.raises(ValueError):
        publish_validation(tmp_path/'bad',inputs=json.loads(panel.input_json),collection=c,
                           evaluation=evaluate_panel(panel,scores))
    assert not (tmp_path/'bad').exists()


@pytest.mark.parametrize('complete',[True,False])
@pytest.mark.parametrize('mutation',['missing','missing_sample','extra','nonnull_u_truth'])
def test_closed_arrival_shape_and_null_u_truth_in_every_publication(tmp_path,complete,mutation):
    panel,scores=panel_and_scores(); c=collection(panel,scores)
    c['complete']=c['runtime']['complete']=complete
    if mutation=='missing':
        del c['arrivals'][0]['original_group_id']
    elif mutation=='missing_sample':
        del c['arrivals'][0]['sample_id']
    elif mutation=='extra':
        c['arrivals'][0]['unbound_provenance']='generated:extra'
    else:
        next(r for r in c['arrivals'] if r['scope']=='U')['true_label']='early_blight'
    with pytest.raises(ValueError):
        publish_validation(tmp_path/'bad',inputs=json.loads(panel.input_json),collection=c,
                           evaluation=evaluate_panel(panel,scores) if complete else None)
    assert not (tmp_path/'bad').exists()


@pytest.mark.parametrize('mutation',[
    'cleanup_false','cleanup_not_bool','stop_reason','stop_missing','cleanup_missing',
    'worker_not_reaped','close_not_acknowledged','worker_missing',
    'failed_scope_load','failed_fold_load','failed_text','extra_text_phase'])
def test_complete_requires_successful_runtime_and_confirmed_cleanup(tmp_path,mutation):
    from leaflab.selective.validation_runner import _counts
    panel,scores=panel_and_scores(); c=collection(panel,scores); runtime=c['runtime']
    if mutation=='cleanup_false':
        runtime['cleanup_known']=False
    elif mutation=='cleanup_not_bool':
        runtime['cleanup_known']=1
    elif mutation=='stop_reason':
        runtime['stop_reason']='producer_cleanup_unknown'
    elif mutation=='stop_missing':
        del runtime['stop_reason']
    elif mutation=='cleanup_missing':
        del runtime['cleanup_events']
    elif mutation=='worker_not_reaped':
        runtime['cleanup_events'][0]['worker_reaped']=False
    elif mutation=='close_not_acknowledged':
        runtime['cleanup_events'][0]['producer_close_acknowledged']=False
    elif mutation=='worker_missing':
        runtime['cleanup_events'].pop()
    elif mutation.startswith('failed_'):
        kind={'failed_scope_load':'scope_load','failed_fold_load':'fold_load','failed_text':'scope_text'}[mutation]
        next(e for e in runtime['events'] if e['kind']==kind)['status']='failed'
    else:
        runtime['events'].append(dict(attempt_id=len(runtime['events']),kind='scope_text',sample_id=None,
                                    count=1,status='success',elapsed_seconds=None))
    runtime['counts']=_counts(runtime['events'])
    root=tmp_path/'bad'
    with pytest.raises(ValueError):
        publish_validation(root,inputs=json.loads(panel.input_json),collection=c,
                           evaluation=evaluate_panel(panel,scores))
    assert not root.exists()


@pytest.mark.parametrize('field,value',[
    ('scope','U'),('source_id','generated:wrong-source'),('component_id','generated:wrong-component'),
    ('original_group_id','generated:wrong-group'),('fold',2),('true_label',None),
    ('scope_reason','generated:wrong-reference')])
def test_arrival_provenance_must_match_frozen_panel(tmp_path,field,value):
    panel,scores=panel_and_scores(); c=collection(panel,scores)
    assert c['arrivals'][0][field]!=value
    c['arrivals'][0][field]=value
    root=tmp_path/'bad'
    with pytest.raises(ValueError):
        publish_validation(root,inputs=json.loads(panel.input_json),collection=c,
                           evaluation=evaluate_panel(panel,scores))
    assert not root.exists()


def test_reservation_is_durable_before_dispatch(tmp_path):
    panel,_=panel_and_scores(); root=tmp_path/'journal'
    j=Journal(root,panel)
    token=j.reserve('scope_image',panel.rows[0].sample_id)
    runtime=json.loads((root/'runtime.json').read_bytes())
    assert runtime['events'][0]['status']=='reserved'
    assert runtime['events'][0]['attempt_id']==token
    assert json.loads((root/'arrivals.jsonl').read_text().splitlines()[0])['scope_status']=='interrupted'
    with pytest.raises(ValueError):
        Journal(root,panel)


def test_complete_reuse_and_projection_hashes(tmp_path,monkeypatch):
    panel,scores=panel_and_scores(); root=tmp_path/'run'
    manifest=publish_validation(root,inputs=json.loads(panel.input_json),
        collection=collection(panel,scores),evaluation=evaluate_panel(panel,scores))
    before={p.name:p.read_bytes() for p in root.iterdir()}
    assert len(before)==9 and manifest['complete'] is True
    monkeypatch.setattr('leaflab.selective.evaluation.evaluate_panel',
                        lambda *a,**k:pytest.fail('reuse must not recompute bootstrap'))
    assert reuse_validation(root,expected_inputs=json.loads(panel.input_json))==manifest
    assert before=={p.name:p.read_bytes() for p in root.iterdir()}


def test_actual_generated_worker_cleanup_can_publish_complete(tmp_path):
    from tests.leaflab._support.selective_validation_generated import GeneratedScope,GeneratedFold,fake_image,healthy_monitor
    from leaflab.selective.validation_runner import collect_generated
    from leaflab.selective.validation_inputs import ScoreRow
    panel,_=panel_and_scores(); root=tmp_path/'spawned'
    c=collect_generated(panel,scope_factory=GeneratedScope,fold_factory=GeneratedFold,
        read_image=fake_image,monitor=healthy_monitor,cancelled=lambda:False,output_root=root)
    assert c['complete'] is True
    assert all(e['worker_reaped'] and e['producer_close_acknowledged'] for e in c['runtime']['cleanup_events'])
    scores=tuple(ScoreRow(**s) for s in c['scores'])
    manifest=publish_validation(root,inputs=json.loads(panel.input_json),collection=c,
                               evaluation=evaluate_panel(panel,scores))
    assert manifest['complete'] is True
    assert reuse_validation(root,expected_inputs=json.loads(panel.input_json))==manifest


def test_per_image_failure_does_not_invalidate_successful_run_lifecycle(tmp_path):
    from leaflab.selective.validation_runner import _counts
    panel,scores=panel_and_scores()
    scores=(replace(scores[0],scope_status='failed',cosines=None,scope_identity_json=None),)+scores[1:]
    c=collection(panel,scores); c['arrivals'][0]['scope_status']='failed'
    event=next(e for e in c['runtime']['events'] if e['kind']=='scope_image')
    event['status']='failed'; c['runtime']['counts']=_counts(c['runtime']['events'])
    root=tmp_path/'complete-with-image-failure'
    manifest=publish_validation(root,inputs=json.loads(panel.input_json),collection=c,
                               evaluation=evaluate_panel(panel,scores))
    assert manifest['complete'] is True
    assert json.loads((root/'runtime.json').read_bytes())['counts']['image_failed']==1
    assert reuse_validation(root,expected_inputs=json.loads(panel.input_json))==manifest


@pytest.mark.parametrize('name',['inputs.json','arrivals.jsonl','scores.jsonl','boundaries.json',
                                'metrics.json','metrics.csv','bootstrap.json','runtime.json'])
def test_tamper_never_repaired(tmp_path,name):
    panel,scores=panel_and_scores(); root=tmp_path/'run'
    publish_validation(root,inputs=json.loads(panel.input_json),collection=collection(panel,scores),
                       evaluation=evaluate_panel(panel,scores))
    (root/name).write_bytes((root/name).read_bytes()+b'changed')
    before={p.name:p.read_bytes() for p in root.iterdir()}
    with pytest.raises(ValueError):
        reuse_validation(root,expected_inputs=json.loads(panel.input_json))
    assert before=={p.name:p.read_bytes() for p in root.iterdir()}


def test_partial_cannot_resume(tmp_path):
    panel,scores=panel_and_scores(); c=collection(panel,scores); c['complete']=False
    c['runtime']['complete']=False
    root=tmp_path/'partial'
    manifest=publish_validation(root,inputs=json.loads(panel.input_json),collection=c,evaluation=None)
    assert manifest['complete'] is False
    with pytest.raises(ValueError,match='partial'):
        reuse_validation(root,expected_inputs=json.loads(panel.input_json))


def test_manifest_flag_cannot_promote_unchanged_partial_projections(tmp_path):
    from leaflab.selective.validation_outputs import encoded
    from leaflab.storage.files import write_blob
    panel,scores=panel_and_scores(); c=collection(panel,scores)
    c['complete']=c['runtime']['complete']=False
    partial=tmp_path/'partial'
    manifest=publish_validation(partial,inputs=json.loads(panel.input_json),collection=c,evaluation=None)
    copied=tmp_path/'copied';copied.mkdir(mode=0o700)
    for p in partial.iterdir():
        if p.name!='manifest.json':
            write_blob(copied/p.name,p.read_bytes())
    manifest['complete']=True
    write_blob(copied/'manifest.json',encoded(manifest))
    before={p.name:p.read_bytes() for p in copied.iterdir()}
    with pytest.raises(ValueError):
        reuse_validation(copied,expected_inputs=json.loads(panel.input_json))
    assert before=={p.name:p.read_bytes() for p in copied.iterdir()}


def test_reuse_checks_manifest_declared_file_lengths(tmp_path):
    from leaflab.selective.validation_outputs import encoded
    panel,scores=panel_and_scores();root=tmp_path/'run'
    manifest=publish_validation(root,inputs=json.loads(panel.input_json),collection=collection(panel,scores),
                                evaluation=evaluate_panel(panel,scores))
    manifest['output_bytes']['scores.jsonl']+=1
    (root/'manifest.json').write_bytes(encoded(manifest))
    before={p.name:p.read_bytes() for p in root.iterdir()}
    with pytest.raises(ValueError):
        reuse_validation(root,expected_inputs=json.loads(panel.input_json))
    assert before=={p.name:p.read_bytes() for p in root.iterdir()}


@pytest.mark.parametrize('failure',['failed_load','unconfirmed_cleanup'])
def test_failed_runtime_remains_preserved_partial(tmp_path,failure):
    from leaflab.selective.validation_runner import _counts
    panel,scores=panel_and_scores(); c=collection(panel,scores)
    c['complete']=c['runtime']['complete']=False
    c['runtime']['stop_reason']='load_failed' if failure=='failed_load' else 'cleanup_unknown'
    if failure=='failed_load':
        c['runtime']['events'][0]['status']='failed'
        c['runtime']['counts']=_counts(c['runtime']['events'])
    else:
        c['runtime']['cleanup_known']=False
        c['runtime']['cleanup_events'][0]['producer_close_acknowledged']=False
    root=tmp_path/'partial'
    manifest=publish_validation(root,inputs=json.loads(panel.input_json),collection=c,evaluation=None)
    assert manifest['complete'] is False
    assert json.loads((root/'runtime.json').read_bytes())==c['runtime']
    assert json.loads((root/'metrics.json').read_bytes())['reason']=='partial_collection'
    before={p.name:p.read_bytes() for p in root.iterdir()}
    with pytest.raises(ValueError,match='partial'):
        reuse_validation(root,expected_inputs=json.loads(panel.input_json))
    assert before=={p.name:p.read_bytes() for p in root.iterdir()}


def test_publication_refuses_contradictory_arrival_success(tmp_path):
    panel,scores=panel_and_scores(); c=collection(panel,scores)
    c['arrivals'][0]['scope_status']='failed'
    with pytest.raises(ValueError):
        publish_validation(tmp_path/'bad',inputs=json.loads(panel.input_json),collection=c,
                           evaluation=evaluate_panel(panel,scores))


def test_complete_requires_accounted_work(tmp_path):
    panel,scores=panel_and_scores(); c=collection(panel,scores)
    c['runtime']['events']=[]
    with pytest.raises(ValueError):
        publish_validation(tmp_path/'bad',inputs=json.loads(panel.input_json),collection=c,
                           evaluation=evaluate_panel(panel,scores))


def test_deferred_publication_has_eight_files_and_no_success_manifest(tmp_path):
    panel,scores=panel_and_scores();root=tmp_path/'prepared'
    draft=publish_validation(root,inputs=json.loads(panel.input_json),collection=collection(panel,scores),
                             evaluation=evaluate_panel(panel,scores),defer_manifest=True)
    assert len(list(root.iterdir()))==8 and not (root/'manifest.json').exists()
    assert draft['complete'] is True
    with pytest.raises(ValueError):reuse_validation(root,expected_inputs=json.loads(panel.input_json))


def test_journal_adopts_only_exact_live_parent_reservation(tmp_path,monkeypatch):
    import os,time
    from leaflab.selective.validation_outputs import encoded
    panel,_=panel_and_scores();root=tmp_path/'reserved';root.mkdir(mode=0o700)
    reservation=dict(parent_pid=os.getppid(),started_monotonic=time.monotonic(),
                     release_sha256='a'*64,status='reserved')
    (root/'runtime.json').write_bytes(encoded(dict(execution_reservation=reservation)))
    with pytest.raises(ValueError):Journal(root,panel,execution_reservation=dict(reservation,parent_pid=-1))
    self_issued=dict(reservation,parent_pid=os.getpid())
    (root/'runtime.json').write_bytes(encoded(dict(execution_reservation=self_issued)))
    with pytest.raises(ValueError):Journal(root,panel,execution_reservation=self_issued)
    (root/'runtime.json').write_bytes(encoded(dict(execution_reservation=reservation)))
    journal=Journal(root,panel,execution_reservation=reservation)
    assert journal.runtime['execution_reservation']==reservation
    with pytest.raises(ValueError):Journal(root,panel,execution_reservation=reservation)
