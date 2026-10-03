import importlib
import json
from pathlib import Path

import pytest


def module():
    return importlib.import_module('experiments.leaf_reference.matched_queue')


def config(tmp_path):
    root=str(tmp_path)
    return dict(method_id='leaf_matched_continuation_v1',phase='matched_leaf_external',seeds=[20260921],
        output=root+'/new',training_manifest=root+'/source.json',validation_manifest=root+'/validation.json',
        prediction_manifest=root+'/heldout.json',prior_source_output=root+'/old',
        resnet_weights=root+'/resnet.pth',efficientnet_weights=root+'/efficientnet.pth',
        openclip_checkpoint=root+'/clip.bin',qwen_snapshot=root+'/qwen',gemma_snapshot=root+'/gemma',
        prior_source_export=dict(filename='combined_leaf_results.tar.gz',bytes=46604044,
            sha256='d91f7d74745dc59d2f593fd84c57c34db41c2088eccc42d5926a19ce89f269d6'),
        protocol_approved=True,paid_run_approved=True,project_ceiling_usd=300,
        rental_started_at_unix=1000,max_hours=6,hourly_usd=.62,gpu_allowance_usd=6,
        remaining_project_usd=160,minimum_free_disk_bytes=10*1024**3)


def test_jobs_exact_sequential_graph(tmp_path):
    jobs=module().jobs(config(tmp_path))
    assert len(jobs)==16 and len({j['id'] for j in jobs})==16
    assert all(j['id'].startswith('train-') for j in jobs[:3])
    assert all(j['id'].startswith('predict-') for j in jobs[3:15])
    assert jobs[-1]['id']=='evaluate-matched'
    assert all(len(j['outputs'])==3 for j in jobs[:3])
    assert all(Path(p).is_relative_to(tmp_path/'new') for j in jobs for p in j['outputs'])
    assert all('student' not in str(j) and 'tomato_matched_baselines' not in str(j) for j in jobs)


def test_streams_reuse_old_compact_and_lora_not_fit(tmp_path):
    m=module();c=config(tmp_path);streams=m.streams(c)
    assert len(streams)==12
    assert streams['whole_ce']['checkpoint']==str(tmp_path/'old/fits/whole_ce-seed-20260921/selected.pt')
    assert streams['qwen_lora']['checkpoint']==str(tmp_path/'old/fits/qwen_lora-seed-20260921/selected.pt')
    assert streams['qwen_pretrained']['checkpoint'] is None
    assert streams['gemma4b']['checkpoint'] is None
    for j in m.jobs(c)[3:15]:
        argv=j['argv']
        assert argv[argv.index('--manifest')+1]==c['prediction_manifest']
        if 'matched_specialists' in ' '.join(argv) or 'matched_vlms' in ' '.join(argv):
            assert argv[argv.index('--source-manifest')+1]==c['training_manifest']
    svm=m.jobs(c)[2]['argv']
    assert svm[svm.index('--device')+1]=='cpu'


@pytest.mark.parametrize('change',[{'seeds':[1]},{'phase':'source_screen'},
    {'project_ceiling_usd':301},{'max_hours':float('nan')},{'hourly_usd':True},
    {'output':'relative/path'},{'remaining_project_usd':301}])
def test_rejects_recipe_budget_and_path_drift(tmp_path,change):
    c=config(tmp_path);c.update(change)
    with pytest.raises(ValueError):module().validate_config(c)


def test_budget_keeps_original_rental_clock(tmp_path):
    m=module();c=config(tmp_path)
    assert m.remaining_seconds(c,now=4600)==5*3600
    assert m.remaining_seconds(c,now=1000+6*3600)==0
    c['gpu_allowance_usd']=1
    with pytest.raises(ValueError):m.validate_config(c)


def test_plan_no_outputs_no_models_and_missing_inputs(tmp_path):
    m=module();c=config(tmp_path)
    report=m.plan(c,now=4600)
    assert report['ready_to_launch'] is False
    assert report['training_jobs']==3 and report['prediction_streams']==12
    assert report['blockers']
    assert not (tmp_path/'new').exists()


def test_relative_config_paths_resolve_from_file_not_cwd(tmp_path):
    c=config(tmp_path);c['output']='runs/result'
    p=tmp_path/'config.json';p.write_text(json.dumps(c))
    assert module().load_config(p)['output']==str(tmp_path/'runs/result')


def test_launch_failed_preflight_never_detaches(tmp_path,monkeypatch):
    launch=importlib.import_module('experiments.leaf_reference.matched_launch')
    p=tmp_path/'config.json';p.write_text(json.dumps(config(tmp_path)))
    monkeypatch.setattr(launch,'detach',lambda *args:pytest.fail('detached invalid run'))
    assert launch.main(['--config',str(p)])==2
