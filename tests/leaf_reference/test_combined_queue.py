import importlib.util
import json
from pathlib import Path
import sys

import pytest


def module():
    assert importlib.util.find_spec('experiments.leaf_reference.combined_queue'), 'combined queue missing'
    from experiments.leaf_reference import combined_queue
    return combined_queue


def config(tmp_path):
    return dict(method_id='combined_leaf_source_v1', phase='source_screen',
        conditions=['whole_ce','tile_ce','blindfold_reconstruction',
                    'blindfold_discriminative','blindfold_combined'], seeds=[20260921],
        training_manifest=str(tmp_path/'source.json'), prediction_manifest=str(tmp_path/'validation.json'),
        output=str(tmp_path/'results'), encoder_weights=str(tmp_path/'base.pth'),
        qwen_snapshot=str(tmp_path/'ebb281ec70b05090aa6165b016eac8ec08e71b17'),
        epochs=10,batch_size=16,image_size=224,learning_rate=.001,threads=2,
        protocol_approved=True,paid_run_approved=False,max_hours=None,hourly_usd=None,
        gpu_allowance_usd=None,remaining_project_usd=None,qwen_epochs=3,
        conditional_student=True)


def test_plan_is_read_only_and_explicit_about_conditional_work(tmp_path):
    q = module()
    result = q.plan(config(tmp_path))
    assert result['training_jobs'] == {'definite':6,'maximum':7}
    assert result['prediction_streams'] == {'definite':7,'maximum':8}
    assert result['command_jobs'] == 23
    assert result['evaluation_jobs'] == 8
    assert result['method_id'] == 'combined_leaf_source_v1'
    assert not result['ready_to_launch']
    assert not (tmp_path/'results').exists()
    assert any('qwen_snapshot' in b for b in result['data_blockers'])


@pytest.mark.parametrize('change',[
    {'method_id':'blindfold_leaf_v1'}, {'phase':'study'}, {'conditional_student':False},
    {'conditional_student':1}, {'qwen_epochs':2}, {'qwen_epochs':True},
    {'seeds':[42]}, {'epochs':20}, {'batch_size':32}, {'threads':1},
    {'remaining_project_usd':float('nan')}])
def test_recipe_is_not_a_search_space(tmp_path,change):
    with pytest.raises(ValueError):
        module().plan({**config(tmp_path),**change})


def test_one_static_schedule_has_no_competing_or_hidden_work(tmp_path):
    q = module(); cfg = config(tmp_path); tasks = q.jobs(cfg)
    assert len(tasks) == len({t['id'] for t in tasks}) == 23
    assert [t['id'].split('-')[0] for t in tasks[:15]] == ['train']*5+['predict']*5+['evaluate']*5
    assert [t['id'] for t in tasks[15:]] == ['teacher-gate','student-run','student-evaluate',
        'train-qwen_lora-seed-20260921','predict-qwen_pretrained-seed-20260921',
        'predict-qwen_lora-seed-20260921','evaluate-qwen_pretrained-seed-20260921',
        'evaluate-qwen_lora-seed-20260921']
    assert tasks[16]['outputs'] == [str(tmp_path/'results/student/receipt.json')]
    assert all(t['argv'][0] == sys.executable for t in tasks)
    assert all('heldout' not in ' '.join(t['argv']) for t in tasks)
    for task in tasks[18:]:
        assert task['argv'][task['argv'].index('--manifest')+1] == cfg['training_manifest']
    for task in tasks[5:15]:
        assert task['argv'][task['argv'].index('--manifest')+1] == cfg['prediction_manifest']
    assert '--resume' in tasks[16]['argv'] and '--resume' in tasks[18]['argv']
    assert len(tasks[19]['outputs']) == len(tasks[20]['outputs']) == 2
    assert '--checkpoint' not in tasks[19]['argv']
    assert '--checkpoint' in tasks[20]['argv']
    assert '--baseline-predictions' in tasks[22]['argv']


def test_config_rebases_snapshot_and_rejects_symlinks(tmp_path):
    q = module(); folder = tmp_path/'config'; folder.mkdir()
    cfg = config(tmp_path); cfg['qwen_snapshot'] = '../models/pin'
    path = folder/'settings.json'; path.write_text(json.dumps(cfg))
    assert q.load_config(path)['qwen_snapshot'] == str(tmp_path/'models/pin')
    (tmp_path/'shortcut').symlink_to(folder,target_is_directory=True)
    cfg['qwen_snapshot'] = '../shortcut/model'
    path.write_text(json.dumps(cfg))
    with pytest.raises(ValueError,match='symlink'):
        q.load_config(path)


def test_asset_admission_checks_index_and_no_model_import(tmp_path,monkeypatch):
    q = module(); root = tmp_path/'pin'; root.mkdir()
    monkeypatch.setattr(q,'validate_snapshot',lambda p:'a'*64)
    for name in ('tokenizer.json','tokenizer_config.json','preprocessor_config.json','chat_template.json'):
        (root/name).write_text('{}')
    (root/'model.safetensors.index.json').write_text(json.dumps({'weight_map':{'a':'part.safetensors'}}))
    with pytest.raises(ValueError,match='shard'):
        q.qwen_assets(root)
    (root/'part.safetensors').write_bytes(b'fixture')
    before = set(sys.modules)
    result = q.qwen_assets(root)
    assert result['snapshot_receipt_sha256'] == 'a'*64
    assert result['weight_files'] == {'part.safetensors':7}
    assert 'transformers' not in set(sys.modules)-before
    (root/'model.safetensors.index.json').write_text(json.dumps({'weight_map':{'a':'../part.safetensors'}}))
    with pytest.raises(ValueError,match='shard'):
        q.qwen_assets(root)


def test_asset_identity_covers_runtime_settings_and_weight_bytes(tmp_path,monkeypatch):
    q = module(); root = tmp_path/'pin'; root.mkdir()
    monkeypatch.setattr(q,'validate_snapshot',lambda p:'a'*64)
    for name in ('tokenizer.json','tokenizer_config.json','preprocessor_config.json','chat_template.json'):
        (root/name).write_text('{}')
    (root/'generation_config.json').write_text('{"eos_token_id": 1}')
    (root/'model.safetensors.index.json').write_text(json.dumps({'weight_map':{'a':'part.safetensors'}}))
    (root/'part.safetensors').write_bytes(b'fixture')
    original = q.qwen_assets(root,hash_weights=True)
    assert 'generation_config.json' in original['processor_sha256']
    assert len(original['weight_sha256']['part.safetensors']) == 64
    (root/'part.safetensors').write_bytes(b'changed')
    assert q.qwen_assets(root,hash_weights=True)['weight_sha256'] != original['weight_sha256']
    (root/'model.safetensors.index.json').write_text(json.dumps({'weight_map':{'a':['bad']}}))
    with pytest.raises(ValueError,match='shard'):
        q.qwen_assets(root)


def test_paid_run_refuses_before_cuda_or_output_creation(tmp_path):
    with pytest.raises(ValueError):
        module().run(config(tmp_path))
    assert not (tmp_path/'results').exists()


def test_remaining_budget_and_elapsed_deadline_are_not_reset(tmp_path):
    q = module()
    result = q.plan({**config(tmp_path),'max_hours':10,'hourly_usd':2,
        'gpu_allowance_usd':10,'remaining_project_usd':5})
    assert any('timeout' in b for b in result['resource_blockers'])
    assert any('remaining' in b for b in result['resource_blockers'])
    from experiments.leaf_reference.queue import execute
    assert q.execute is execute


def test_launcher_uses_existing_detachment_not_terminal_job(tmp_path,monkeypatch):
    assert importlib.util.find_spec('experiments.leaf_reference.combined_launch'), 'combined launcher missing'
    from experiments.leaf_reference import combined_launch
    captured = {}
    def popen(argv,**kwargs):
        captured.update(kwargs)
        return object()
    monkeypatch.setattr(combined_launch.detach.__globals__['subprocess'],'Popen',popen)
    combined_launch.detach(['fixture'],tmp_path/'run.log')
    assert captured['start_new_session'] and captured['close_fds']
    assert captured['stdin'] == -3
