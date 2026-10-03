import importlib.util
import json
from pathlib import Path

import pytest


def module():
    assert importlib.util.find_spec('experiments.leaf_reference.automatic_queue'), 'automatic queue missing'
    from experiments.leaf_reference import automatic_queue
    return automatic_queue


def config(tmp_path):
    return dict(method_id='automatic_leaf_consistency_v1', phase='source_screen',
                conditions=['whole_ce', 'two_view_ce', 'two_view_js'], seeds=[20260921],
                training_manifest=str(tmp_path/'source.json'),
                prediction_manifest=str(tmp_path/'validation.json'),
                output=str(tmp_path/'out'), encoder_weights=str(tmp_path/'base.pth'),
                epochs=10, batch_size=16, image_size=224, learning_rate=.001, threads=1,
                protocol_approved=True, paid_run_approved=False,
                max_hours=None, hourly_usd=None, gpu_allowance_usd=None,
                remaining_project_usd=None)


def test_no_annotation_or_pilot_gate_in_new_plan(tmp_path):
    q = module()
    result = q.plan(config(tmp_path))
    assert result['training_jobs'] == result['prediction_streams'] == 3
    assert result['evaluation_jobs'] == 3
    assert not result['ready_to_launch']
    assert not any(word in ' '.join(result['blockers']).lower() for word in ('annotator', 'annotations', 'pilot'))
    assert not (tmp_path/'out').exists()


def test_jobs_are_new_source_only_and_matched(tmp_path):
    q = module()
    jobs = q.jobs(config(tmp_path))
    assert len(jobs) == 9
    assert all('--annotations' not in j['argv'] for j in jobs)
    assert all('experiments.leaf_reference.automatic_' in ' '.join(j['argv']) for j in jobs)
    evaluations = jobs[6:]
    for job in evaluations:
        assert '--baseline-predictions' in job['argv']
        assert 'two_view_ce-seed-20260921.jsonl' in ' '.join(job['argv'])
    assert len(jobs[3]['outputs']) == 2


@pytest.mark.parametrize('change', [
    {'method_id':'old_manual'}, {'phase':'exploratory_evaluation'},
    {'conditions':['whole_ce','whole_ce']}, {'seeds':[1,1]},
    {'batch_size':True}, {'epochs':0}, {'remaining_project_usd':float('nan')},
])
def test_invalid_config_refused(tmp_path,change):
    with pytest.raises(ValueError):
        module().plan({**config(tmp_path),**change})


def test_budget_cannot_spend_total_again_or_exceed_timeout_allowance(tmp_path):
    result=module().plan({**config(tmp_path), 'max_hours':10,'hourly_usd':2,
                          'gpu_allowance_usd':10,'remaining_project_usd':5})
    assert any('timeout' in x for x in result['blockers'])
    assert any('remaining' in x for x in result['blockers'])


def test_config_paths_resolved_from_config_directory(tmp_path):
    q=module(); cfg=config(tmp_path)
    cfg.update(training_manifest='prepared/source.json', output='results')
    path=tmp_path/'config.json'; path.write_text(json.dumps(cfg))
    loaded=q.load_config(path)
    assert loaded['training_manifest']==str(tmp_path/'prepared/source.json')
    assert loaded['output']==str(tmp_path/'results')


def test_shipped_parent_relative_paths_are_canonical(tmp_path):
    q=module(); folder=tmp_path/'experiments'/'leaf_reference'; folder.mkdir(parents=True)
    cfg=config(tmp_path); cfg['output']='../../results/automatic_leaf_source_screen'
    path=folder/'config.json'; path.write_text(json.dumps(cfg))
    loaded=q.load_config(path)
    assert loaded['output']==str(tmp_path/'results/automatic_leaf_source_screen')
    assert all('..' not in Path(name).parts for job in q.jobs(loaded) for name in job['outputs'])


def test_config_does_not_hide_symlinks_when_canonicalizing(tmp_path):
    q=module(); actual=tmp_path/'actual'; actual.mkdir()
    (tmp_path/'link').symlink_to(actual, target_is_directory=True)
    cfg=config(tmp_path); cfg['output']='link/results'
    path=tmp_path/'config.json'; path.write_text(json.dumps(cfg))
    with pytest.raises(ValueError,match='symlink'):
        q.load_config(path)


def test_validation_must_match_all_source_validation_rows():
    q=module()
    source={'items':[{'image_id':'a','split':'train'}, {'image_id':'b','split':'validation','dataset_id':'plantvillage'}]}
    valid={'items':[source['items'][1]]}
    q.validate_prediction_population(source,valid)
    with pytest.raises(ValueError,match='validation'):
        q.validate_prediction_population(source,{'items':[]})
    with pytest.raises(ValueError,match='validation'):
        q.validate_prediction_population(source,{'items':[dict(source['items'][1],split='external')]})


def test_real_prepared_inputs_are_ready_without_annotations(monkeypatch, tmp_path):
    q=module()
    from experiments.leaf_reference import automatic_data
    cfg=config(tmp_path)
    for name in ('source.json','validation.json'):
        (tmp_path/name).write_text('{}')
    (tmp_path/'base.pth').write_bytes(b'fixture base')
    import hashlib
    monkeypatch.setattr(q,'BASE_SHA256',hashlib.sha256(b'fixture base').hexdigest())
    validation={'image_id':'v','split':'validation','dataset_id':'plantvillage'}
    def load(path,purpose):
        return {'items':[{'image_id':'t','split':'train'},validation]} if purpose=='train' else {'items':[validation]}
    monkeypatch.setattr(automatic_data,'load_whole_image_manifest',load)
    result=q.plan(cfg)
    assert result['local_inputs_ready'] and not result['ready_to_launch']
    approved={**cfg,'max_hours':1,'hourly_usd':.6,'gpu_allowance_usd':1,
              'remaining_project_usd':10,'paid_run_approved':True}
    assert q.plan(approved)['ready_to_launch']


def test_detach_uses_no_terminal_and_new_session(tmp_path,monkeypatch):
    from experiments.leaf_reference import automatic_launch
    captured={}
    def popen(argv,**kwargs):
        captured.update(kwargs)
        return object()
    monkeypatch.setattr(automatic_launch.detach.__globals__['subprocess'],'Popen',popen)
    automatic_launch.detach(['fixture'],tmp_path/'run.log')
    assert captured['start_new_session'] is True
    assert captured['close_fds'] is True
    assert captured['stdin'] == -3
