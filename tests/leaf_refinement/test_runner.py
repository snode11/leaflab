"""Bounded runner checks: generated metadata and inert child processes only."""
import importlib
import json
from pathlib import Path
import subprocess
import sys
import time

import pytest


def api():
    return importlib.import_module('experiments.leaf_refinement.runner')


def test_help_is_inert():
    result=subprocess.run([sys.executable,'-B','-m','experiments.leaf_refinement.runner','--help'],
                          capture_output=True,text=True)
    assert result.returncode==0 and '--config-sha256' in result.stdout


def test_wrong_config_hash_and_unclosed_config_refuse_before_output(tmp_path):
    path=tmp_path/'run.json'; path.write_text('{}')
    with pytest.raises(ValueError):api().check(path,'0'*64)
    from experiments.leaf_refinement.campaign import file_sha256
    with pytest.raises(ValueError):api().check(path,file_sha256(path))
    assert list(tmp_path.iterdir())==[path]


@pytest.mark.parametrize('change',[{'reserve':'119'},{'prior_obligation':'0'}, {'started_at':None},
                                    {'deadline':0}, {'outstanding':None}, {'outstanding':'-1'}])
def test_runner_preserves_explicit_original_budget(change):
    from tests.leaf_refinement._support import budget
    value=dict(budget(),prior_obligation='20');value.update(change)
    with pytest.raises(ValueError):api().effective_budget(value,now=1.)


def test_prior_obligation_added_once_without_new_clock():
    from tests.leaf_refinement._support import budget
    original=dict(budget(),prior_obligation='20')
    effective=api().effective_budget(original,now=1.)
    assert effective['outstanding']=='20' and original['outstanding']=='0'
    assert effective['started_at']==0 and effective['deadline']==1000
    assert effective['reserve']=='120'


def test_supervisor_terminates_only_owned_stalled_child():
    started=time.time()
    with pytest.raises(TimeoutError):
        api().supervise([sys.executable,'-B','-c','import time; time.sleep(30)'],stop_at=started+.15)
    assert time.time()-started<5


def test_supervisor_success_and_failure_are_not_confused():
    assert api().supervise([sys.executable,'-B','-c','pass'],stop_at=time.time()+5)==0
    with pytest.raises(ValueError):
        api().supervise([sys.executable,'-B','-c','raise SystemExit(3)'],stop_at=time.time()+5)


def test_worker_composition_releases_source_encoder_before_target_and_exports_last(tmp_path,monkeypatch):
    mod=api();events=[]
    import weakref
    class Encoder: pass
    encoder=Encoder();reference=weakref.ref(encoder)
    loaded=[encoder];del encoder
    prepared=dict(authority={'records':[{'image_id':'generated'}]},incumbent={'rows':[]})
    config=dict(cache_root=str(tmp_path/'cache'),image_root=str(tmp_path),campaign_root=str(tmp_path/'run'),
                archive_path=str(tmp_path/'out.tar.gz'),cache_max_seconds=1.,device='cpu')
    checked=dict(config=config,budget={},prepared=prepared,bundle={},feature_identity={},encoder_identity={},
                 cpu_receipt={},expected_cpu_identities={},paths={'admission':tmp_path/'admission'},
                 campaign_identity={})
    monkeypatch.setattr(mod,'check',lambda *args:checked)
    monkeypatch.setattr(mod,'effective_budget',lambda budget,**kwargs:budget)
    from experiments.leaf_refinement import assets,cache,runtime,campaign,export
    monkeypatch.setattr(assets,'load_encoder',lambda path:(loaded.pop(),{}))
    monkeypatch.setattr(runtime,'engineering_predictor',lambda encoder,*args,**kwargs:encoder)
    monkeypatch.setattr(cache,'FeatureCache',lambda *args:object())
    monkeypatch.setattr(cache,'populate_cache',lambda *args,**kwargs:events.append('cache'))
    def target(*args,**kwargs):
        assert reference() is None
        events.append('target_setup');return object()
    monkeypatch.setattr(campaign,'make_target_executor',target)
    def executor(*args,**kwargs):
        def run():pass
        run.input_sha256='a'*64;return run
    monkeypatch.setattr(campaign,'make_training_executor',executor)
    monkeypatch.setattr(campaign,'execute_campaign',lambda *args,**kwargs:events.append('queue') or {'complete':True,'outcome':'no_go'})
    monkeypatch.setattr(export,'export_campaign',lambda *args:events.append('export') or {'archive_sha256':'b'*64})
    result=mod.worker(tmp_path/'config','a'*64)
    assert events==['cache','target_setup','queue','export'] and result['outcome']=='no_go'


def test_run_preserves_failed_ownership_marker_and_never_launches_twice(tmp_path,monkeypatch):
    from tests.leaf_refinement._support import budget
    mod=api();calls=[]
    monkeypatch.setattr(mod,'check',lambda *args:dict(budget=budget(),config={'campaign_root':str(tmp_path/'run')}))
    def timeout(command,**kwargs):
        calls.append(command);raise TimeoutError('owned child stopped')
    monkeypatch.setattr(mod,'supervise',timeout)
    with pytest.raises(TimeoutError):mod.run(tmp_path/'config','a'*64)
    marker=tmp_path/'run.runner.lock';assert marker.is_file()
    before=marker.read_bytes()
    with pytest.raises(ValueError):mod.run(tmp_path/'config','a'*64)
    assert marker.read_bytes()==before and len(calls)==1


@pytest.mark.parametrize('fault',[None,'archive_parent','campaign_file'])
def test_closed_config_delegates_authority_checks_and_existing_run_skips_full_reservation(tmp_path,monkeypatch,fault):
    import hashlib
    from tests.leaf_refinement._support import budget
    from experiments.leaf_refinement import evaluate,assets
    from experiments.leaf_reference import cross_source_campaign_evaluate as accepted
    mod=api();events=[];prepared_root=tmp_path/'prepared';prepared_root.mkdir()
    names={'inputs/source.json'}|{f'results/cross_source/fold-{f}/{n}' for f in range(3) for n in ('receipt.json','held_predictions.jsonl')}
    for name in names:
        p=prepared_root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'{}')
    sha=lambda data:hashlib.sha256(data).hexdigest()
    contents=dict(source_manifest={},heldout_manifest={},cpu_receipt={},
        incumbent_inventory={name:sha(b'{}') for name in names},
        admission=dict(schema_version=1,architecture='dinov2_vits14',source_revision=assets.SOURCE_REVISION,
            source_files={},weights_sha256=assets.ENCODER_SHA256,weights_bytes=assets.ENCODER_BYTES,license='Apache-2.0'),
        budget=dict(budget(),prior_obligation='20',started_at=0.,deadline=40.,max_compute_seconds=40.))
    files={}
    for name,value in contents.items():
        p=tmp_path/(name+'.json');p.write_text(json.dumps(value));files[name]={'path':str(p),'sha256':sha(p.read_bytes())}
    # The exact source bytes must match the retained source member.
    (prepared_root/'inputs/source.json').write_bytes((tmp_path/'source_manifest.json').read_bytes())
    root=tmp_path/'run';root.mkdir();(tmp_path/'images').mkdir()
    cfg=dict(schema_version=1,files=files,incumbent_root=str(prepared_root),cache_root=str(tmp_path/'cache'),
        image_root=str(tmp_path/'images'),campaign_root=str(root),archive_path=str(tmp_path/'outside.tar.gz'),
        cache_max_seconds=1.,device='cpu',code_sha256s={n:sha((Path(mod.__file__).parent/n).read_bytes()) for n in mod.CODE_FILES})
    monkeypatch.setattr(mod.time,'time',lambda:15.)
    monkeypatch.setattr(evaluate,'prepare_incumbent',lambda *args,**kwargs:events.append('incumbent') or
        dict(authority=dict(synthetic=True,source_manifest_sha256=sha(b'{}'),labels=list(evaluate.LABELS))))
    monkeypatch.setattr(accepted,'admit_campaign',lambda *args,**kwargs:events.append('population') or {'source_manifest_sha256':sha(b'{}')})
    monkeypatch.setattr(evaluate,'validate_cpu',lambda *args:events.append('cpu'))
    if fault=='archive_parent':cfg['archive_path']=str(tmp_path/'missing'/'out.tar.gz')
    if fault=='campaign_file':root.rmdir();root.write_bytes(b'not a directory')
    path=tmp_path/'config.json';path.write_text(json.dumps(cfg))
    if fault:
        with pytest.raises(ValueError):mod.check(path,sha(path.read_bytes()))
        assert events==[]
        return
    checked=mod.check(path,sha(path.read_bytes()))
    assert events==['incumbent','population','cpu'] and checked['budget']['started_at']==0
