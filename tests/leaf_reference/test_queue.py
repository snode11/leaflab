"""Queue safety tests use tiny local processes, never a rented GPU."""
import importlib.util
import hashlib
import json
import sys
from pathlib import Path

import pytest


def queue():
    assert importlib.util.find_spec('experiments.leaf_reference.queue') is not None, 'headless queue is missing'
    from experiments.leaf_reference import queue
    return queue


def test_prepare_mode_lists_jobs_without_writing(tmp_path):
    q = queue()
    config = dict(output=str(tmp_path / 'results'), modes=['raw_crop', 'log_relative'], seeds=[7, 8],
                  training_manifest='missing.json', annotations='missing-annotations.json', epochs=2,
                  batch_size=4, learning_rate=0.001, image_size=32,
                  protocol_approved=False, paid_run_approved=False, max_hours=None,
                  hourly_usd=None, gpu_allowance_usd=None)
    result = q.plan(config)
    assert result['training_jobs'] == 4
    assert not result['ready_to_launch']
    assert 'protocol_approved' in ' '.join(result['blockers'])
    assert not Path(config['output']).exists()


@pytest.mark.parametrize('overrides', [
    {'seeds': [1, 1]}, {'modes': ['log_relative', 'log_relative']},
    {'modes': ['unknown']}, {'epochs': 0}, {'batch_size': True},
    {'max_hours': -1}, {'hourly_usd': float('nan')}, {'gpu_allowance_usd': -1},
    {'batch_size': 1}, {'batch_size': 65}, {'epochs': 51},
    {'image_size': 31}, {'image_size': 513}, {'learning_rate': .101},
])
def test_invalid_queue_is_rejected(tmp_path, overrides):
    q=queue()
    config=dict(output=str(tmp_path/'out'), modes=['raw_crop'], seeds=[1], epochs=2,
                batch_size=4, learning_rate=.001,image_size=32,max_hours=None,
                hourly_usd=None,gpu_allowance_usd=None,training_manifest='missing',annotations='missing')
    with pytest.raises(ValueError): q.plan({**config, **overrides})


def test_budget_must_cover_full_timeout(tmp_path):
    q=queue()
    config=dict(output=str(tmp_path/'out'),modes=['raw_crop'],seeds=[1],epochs=2,batch_size=4,
                learning_rate=.001,image_size=32,max_hours=20,hourly_usd=1,gpu_allowance_usd=10,
                training_manifest='missing',annotations='missing')
    assert any('budget' in text.lower() for text in q.plan(config)['blockers'])


def test_execute_remembers_completed_work_and_cumulative_clock(tmp_path):
    q=queue()
    marker=tmp_path/'count.txt'
    code='from pathlib import Path; p=Path('+repr(str(marker))+'); p.write_text(str(int(p.read_text())+1) if p.exists() else "1")'
    jobs=[{'id':'synthetic-step','argv':[sys.executable,'-c',code]}]
    output=tmp_path/'queue'
    first=q.execute(jobs,output,identity='fixture',max_seconds=10)
    second=q.execute(jobs,output,identity='fixture',max_seconds=10)
    assert marker.read_text()=='1'
    assert first['started_at']==second['started_at']
    assert second['status']=='complete'
    with pytest.raises(ValueError,match='identity'):
        q.execute(jobs,output,identity='different',max_seconds=10)


def test_failure_is_retained_and_not_marked_complete(tmp_path):
    q=queue()
    jobs=[{'id':'failed','argv':[sys.executable,'-c','raise SystemExit(3)']}]
    result=q.execute(jobs,tmp_path/'out',identity='fixture',max_seconds=10)
    assert result['status']=='failed'
    assert result['exit_code']==3
    assert result['completed']==[]


def test_timeout_records_a_bounded_failure(tmp_path):
    q=queue()
    jobs=[{'id':'slow','argv':[sys.executable,'-c','import time; time.sleep(1)']}]
    result=q.execute(jobs,tmp_path/'out',identity='fixture',max_seconds=.05)
    assert result['status']=='budget_timeout'
    assert result['completed']==[]


def test_missing_or_modified_completed_output_is_not_silently_skipped(tmp_path):
    q=queue()
    artifact=tmp_path/'selected.pt'
    code='from pathlib import Path; Path('+repr(str(artifact))+').write_bytes(b"fixture")'
    jobs=[{'id':'train-fixture','argv':[sys.executable,'-c',code], 'outputs':[str(artifact)]}]
    q.execute(jobs,tmp_path/'out',identity='fixture',max_seconds=10)
    artifact.write_bytes(b'changed')
    with pytest.raises(ValueError,match='output'):
        q.execute(jobs,tmp_path/'out',identity='fixture',max_seconds=10)


def test_zero_exit_without_promised_output_is_failure(tmp_path):
    q=queue()
    jobs=[{'id':'missing','argv':[sys.executable,'-c','pass'], 'outputs':[str(tmp_path/'missing')]}]
    with pytest.raises(ValueError,match='output'):
        q.execute(jobs,tmp_path/'out',identity='fixture',max_seconds=10)
    state=json.loads((tmp_path/'out/queue-state.json').read_text())
    assert state['status'] != 'complete' and not state['completed']


def test_producer_record_preserves_input_content_and_refuses_changed_rerun(tmp_path):
    q=queue()
    output=tmp_path/'out'
    bound={'config':{'seed':7},'source':{'train.py':'abc'},'input_documents':{'manifest':{'items':[]}}}
    q.record_inputs(output,bound)
    saved=json.loads((output/'producer/run-inputs.json').read_text())
    assert saved==bound
    q.record_inputs(output,bound)
    with pytest.raises(ValueError,match='producer'):
        q.record_inputs(output,{**bound,'source':{'train.py':'changed'}})


def test_real_queue_requires_explicit_initialization(tmp_path):
    q=queue()
    config=dict(output=str(tmp_path/'out'),modes=['raw_crop'],seeds=[1],epochs=2,batch_size=4,
                learning_rate=.001,image_size=32,max_hours=None,hourly_usd=None,gpu_allowance_usd=None,
                training_manifest='missing',annotations='missing')
    assert any('initialization' in x.lower() for x in q.plan(config)['blockers'])
    config.update(initialization='random')
    assert '--from-scratch' in q.jobs(config)[0]['argv']
    config.update(initialization='imagenet',encoder_weights=str(tmp_path/'weights.pth'))
    assert any('encoder' in x.lower() for x in q.plan(config)['blockers'])


def test_prediction_job_tracks_its_input_binding(tmp_path):
    q=queue()
    config=dict(output=str(tmp_path/'out'),modes=['raw_crop'],seeds=[1],epochs=2,batch_size=4,
                learning_rate=.001,image_size=32, training_manifest='source.json',annotations='source.annotations.json',
                prediction_manifest='validation.json',prediction_annotations='validation.annotations.json')
    prediction=q.jobs(config)[-1]
    assert len(prediction['outputs'])==2
    assert prediction['outputs'][1]==prediction['outputs'][0]+'.binding.json'


def test_prediction_binding_preflight_happens_before_any_training(tmp_path,monkeypatch):
    from experiments.leaf_reference import data, train
    q=queue()
    manifest=tmp_path/'prediction.json'; manifest.write_text('{}')
    annotations=tmp_path/'annotations.json'; annotations.write_text('{}')
    monkeypatch.setattr(data,'load_manifest',lambda path: {'items':[{'split':'validation','dataset_id':'plantvillage'}]})
    config=dict(output=str(tmp_path/'out'),modes=['raw_crop'],seeds=[1],epochs=2,batch_size=4,
                learning_rate=.001,image_size=32,max_hours=None,hourly_usd=None,gpu_allowance_usd=None,
                training_manifest='missing',annotations='missing',prediction_manifest=str(manifest),
                prediction_annotations=str(annotations))
    result=q.plan(config)
    assert any('Prediction input preflight' in x for x in result['blockers'])
    assert not (tmp_path/'out').exists()


@pytest.mark.parametrize('pilot_state', ['missing', 'different', 'matching'])
def test_passing_readiness_must_bind_the_selected_pilot(tmp_path, pilot_state):
    q = queue()
    pilot = tmp_path / 'pilot.json'
    pilot_bytes = b'{"panel": "leaf-only-v2"}'
    if pilot_state != 'missing':
        pilot.write_bytes(pilot_bytes)
    report = tmp_path / 'readiness.json'
    digest = hashlib.sha256(pilot_bytes).hexdigest() if pilot_state == 'matching' else '0' * 64
    report.write_text(json.dumps({'pilot_gate_passed': True, 'manifest_sha256': digest}))
    config = dict(output=str(tmp_path / 'out'), modes=['raw_crop'], seeds=[1],
                  epochs=2, batch_size=4, learning_rate=.001, image_size=32,
                  initialization='random', training_manifest='missing-source', annotations='missing-annotations',
                  pilot_manifest=str(pilot), readiness_report=str(report),
                  max_hours=None, hourly_usd=None, gpu_allowance_usd=None)
    result = q.plan(config)
    pilot_blockers = [message for message in result['blockers'] if 'pilot' in message.lower()]
    if pilot_state == 'matching':
        assert not pilot_blockers
    else:
        assert pilot_blockers
    assert not Path(config['output']).exists()
