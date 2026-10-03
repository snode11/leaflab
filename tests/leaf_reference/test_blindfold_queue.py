import importlib.util
import json
from pathlib import Path

import pytest


def module():
    assert importlib.util.find_spec('experiments.leaf_reference.blindfold_queue'), 'blindfold queue missing'
    from experiments.leaf_reference import blindfold_queue
    return blindfold_queue


def config(tmp_path):
    return dict(method_id='blindfold_leaf_v1', phase='source_screen',
                conditions=['whole_ce', 'tile_ce', 'blindfold_reconstruction',
                            'blindfold_discriminative', 'blindfold_combined'], seeds=[20260921],
                training_manifest=str(tmp_path/'source.json'), prediction_manifest=str(tmp_path/'validation.json'),
                output=str(tmp_path/'results'), encoder_weights=str(tmp_path/'base.pth'),
                epochs=10, batch_size=16, image_size=224, learning_rate=.001, threads=2,
                protocol_approved=True, paid_run_approved=False, max_hours=None, hourly_usd=None,
                gpu_allowance_usd=None, remaining_project_usd=None)


def test_plan_is_nonmutating_five_arm_source_only(tmp_path):
    result = module().plan(config(tmp_path))
    assert result['method_id'] == 'blindfold_leaf_v1'
    assert result['training_jobs'] == result['prediction_streams'] == result['evaluation_jobs'] == 5
    assert not result['ready_to_launch']
    assert not (tmp_path/'results').exists()
    assert not any(word in ' '.join(result['blockers']) for word in ('annotation', 'drawing'))


@pytest.mark.parametrize('change', [
    {'method_id':'automatic_leaf_consistency_v1'}, {'phase':'external'},
    {'conditions':['whole_ce']}, {'seeds':[42]}, {'epochs':1}, {'batch_size':8},
    {'image_size':112}, {'learning_rate':.01}, {'threads':1}, {'remaining_project_usd':float('nan')},
])
def test_frozen_recipe_and_resource_numbers(tmp_path, change):
    with pytest.raises(ValueError):
        module().plan({**config(tmp_path), **change})


def test_budget_uses_remaining_allowance_not_new_300_dollars(tmp_path):
    result = module().plan({**config(tmp_path), 'max_hours':10, 'hourly_usd':2,
                            'gpu_allowance_usd':10, 'remaining_project_usd':5})
    assert any('timeout' in x for x in result['blockers'])
    assert any('remaining' in x for x in result['blockers'])


def test_jobs_use_matched_tiles_and_no_test_or_manual_inputs(tmp_path):
    tasks = module().jobs(config(tmp_path))
    assert len(tasks) == 15
    assert [t['id'].split('-')[0] for t in tasks] == ['train']*5 + ['predict']*5 + ['evaluate']*5
    assert all('experiments.leaf_reference.blindfold_' in ' '.join(t['argv']) for t in tasks)
    assert all('--annotations' not in t['argv'] and '--image-size' not in t['argv'] for t in tasks)
    assert all('--resume' in t['argv'] for t in tasks[:5])
    for task in tasks[5:]:
        assert str(tmp_path/'validation.json') in task['argv']
    for task in tasks[10:]:
        assert 'tile_ce-seed-20260921.jsonl' in ' '.join(task['argv'])
    assert len(tasks[5]['outputs']) == 2


def test_relative_config_paths_stay_canonical_and_symlinks_rejected(tmp_path):
    folder = tmp_path/'experiments'/'leaf_reference'
    folder.mkdir(parents=True)
    settings = config(tmp_path)
    settings['output'] = '../../results/blindfold'
    path = folder/'config.json'
    path.write_text(json.dumps(settings))
    loaded = module().load_config(path)
    assert loaded['output'] == str(tmp_path/'results'/'blindfold')
    assert all('..' not in Path(p).parts for j in module().jobs(loaded) for p in j['outputs'])
    (tmp_path/'link').symlink_to(folder, target_is_directory=True)
    settings['output'] = '../../link/results'
    path.write_text(json.dumps(settings))
    with pytest.raises(ValueError, match='symlink'):
        module().load_config(path)


def test_validation_must_be_exact_original_population():
    q = module()
    source = {'items':[{'image_id':'a', 'split':'train'}, {'image_id':'b','split':'validation'}]}
    q.validate_prediction_population(source, {'items':[source['items'][1]]})
    with pytest.raises(ValueError, match='validation'):
        q.validate_prediction_population(source, {'items':[]})


def test_detach_still_uses_new_session_no_terminal(tmp_path, monkeypatch):
    assert importlib.util.find_spec('experiments.leaf_reference.blindfold_launch'), 'blindfold launcher missing'
    from experiments.leaf_reference import blindfold_launch
    captured = {}
    def popen(argv, **kwargs):
        captured.update(kwargs)
        return object()
    monkeypatch.setattr(blindfold_launch.detach.__globals__['subprocess'], 'Popen', popen)
    blindfold_launch.detach(['fixture'], tmp_path/'run.log')
    assert captured['start_new_session'] and captured['close_fds']
    assert captured['stdin'] == -3
