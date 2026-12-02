"""Generated metadata and real spawn; native execution is never admitted here."""
import json
import multiprocessing
from pathlib import Path
import time

import pytest

from tests.leaflab.selective.test_selective_native_inputs import native_tree
from tests.leaflab._support.selective_validation_generated import healthy_monitor
from leaflab.selective.native_inputs import prepare_native_inputs
from leaflab.selective.native_compatibility import (
    COMPATIBILITY_ADMISSIONS, COMPATIBILITY_LIMITS, main, compatibility_admission,
    collect_compatibility, validate_loaded_identity)
from leaflab.inference.contracts import canonical


class FakeScope:
    def __init__(self,spec): self.spec=spec
    def __enter__(self): return self
    def identity(self):
        p=self.spec['scope']; r=self.spec['runtime']
        return dict(schema_version=1,model_id='ViT-B-32',model_revision='laion2b_s34b_b79k',
            dimensions=512,checkpoint_sha256=p['checkpoint_sha256'],checkpoint_bytes=p['checkpoint_bytes'],
            tokenizer=dict(name='ViT-B-32',context_length=77,config_sha256=p['config_sha256'],bpe_sha256=p['bpe_sha256']),
            producer=dict(adapter_version='openclip-retrieval-v1',source_sha256=p.get('source_sha256',{})),
            preprocessing=dict(native={'size':224},orientation='EXIF-transpose-once-before-RGB',transform='native-eval'),
            runtime=dict(python=r['python'],torch=r['packages']['torch'],open_clip=r['packages']['open-clip-torch'],
                device='cpu',precision='float32',batch_size=1,threads=2))
    def encode_text(self,text): return [1.]+[0.]*511
    def encode_image(self,data): return [1.]+[0.]*511
    def __exit__(self,*args): pass


class FakeFold:
    def __init__(self,spec): self.spec=spec
    def __enter__(self): return self
    def identity(self): return self.spec['binding']['metadata']
    def predict(self,record,*,deadline):
        assert record['scope']=='U' and Path(record['path']).is_absolute()
        return dict(probabilities=[.5,.25,.25],predicted_label='early_blight',identity=self.identity())
    def __exit__(self,*args): pass


class WrongFold(FakeFold):
    def identity(self): return dict(generated='compact',fold=self.spec['fold'])


class SlowScope(FakeScope):
    def encode_image(self,data): time.sleep(2); return super().encode_image(data)


class BadCloseScope(FakeScope):
    def __exit__(self,*args): raise RuntimeError('secret third-party path')


class BadVectorScope(FakeScope):
    def encode_image(self,data): return [2.]+[0.]*511


class FailingScope(FakeScope):
    def __enter__(self):raise ImportError('secret dependency path')


class FailedImageScope(FakeScope):
    def encode_image(self,data):raise ValueError('secret decode path')


class FailedPredictFold(FakeFold):
    def predict(self,*args,**kwargs):raise ValueError('secret prediction path')


def forbid(*args,**kwargs): raise AssertionError('no producer or image access on reuse')


def run(preparation,root,**kwargs):
    return collect_compatibility(preparation,root,scope_factory=kwargs.pop('scope_factory',FakeScope),
        fold_factory=kwargs.pop('fold_factory',FakeFold),
        read_image=kwargs.pop('read_image',lambda row: row.sample_id.encode()),
        monitor=kwargs.pop('monitor',healthy_monitor),cancelled=kwargs.pop('cancelled',lambda:False),**kwargs)


def test_public_gate_is_before_any_read_import_or_mkdir(tmp_path,monkeypatch):
    assert COMPATIBILITY_ADMISSIONS==()
    monkeypatch.setattr(Path,'read_bytes',forbid); monkeypatch.setattr(Path,'mkdir',forbid)
    assert main(['run','--preparation',str(tmp_path/'panel'),'--output',str(tmp_path/'probe')])==3
    with pytest.raises(ValueError,match='compatibility_unavailable'):
        compatibility_admission(tmp_path/'panel',tmp_path/'probe')
    assert main(['--help'])==0
    from leaflab.selective.validation_runner import NATIVE_RELEASES,native_release
    assert NATIVE_RELEASES==()
    with pytest.raises(ValueError): native_release()


def test_real_spawn_subset_only_and_immutable_reuse(native_tree,tmp_path):
    p=prepare_native_inputs(native_tree);root=tmp_path/'probe'
    result=run(p,root)
    assert result['complete'] is True
    assert result['artifact_kind']=='selective-cpu-compatibility'
    assert result['scientific_execution'] is False and result['policy_activation'] is False
    assert set(x['sample_id'] for x in result['evidence'])==set(p.compatibility_ids)
    c=result['runtime']['counts']
    assert c['scope_loads']==1 and c['text_encodes']==10 and c['image_completed']==3
    assert c['fold_loads']==3 and c['specialist_completed']==3 and c['specialist_views']==30
    assert c['supported_fresh_forwards']==0
    assert len(result['runtime']['cleanup_events'])==4 and not multiprocessing.active_children()
    assert all(x['reference_label'] is None for x in result['evidence'])
    before={x.name:x.read_bytes() for x in root.iterdir()}
    repeated=run(p,root,scope_factory=forbid,fold_factory=forbid,read_image=forbid,monitor=forbid,cancelled=forbid)
    assert repeated['reused'] is True
    assert before=={x.name:x.read_bytes() for x in root.iterdir()}


def test_wrong_full_fold_identity_is_not_accounted_as_success(native_tree,tmp_path):
    p=prepare_native_inputs(native_tree);result=run(p,tmp_path/'probe',fold_factory=WrongFold)
    assert not result['complete'] and result['runtime']['counts']['fold_loads']==0
    assert result['runtime']['counts']['unknown_attempts']==1
    assert not multiprocessing.active_children()


@pytest.mark.parametrize('field', ['fold','model_seed','checkpoint_sha256','environment'])
def test_full_metadata_identity_mismatch_refuses(native_tree,field):
    p=prepare_native_inputs(native_tree);binding=json.loads(p.bindings_json)['folds'][0]
    spec=dict(kind='fold',binding=binding)
    value=json.loads(json.dumps(binding['metadata']));value[field]='changed'
    with pytest.raises(ValueError):validate_loaded_identity(spec,value)
    value=dict(binding['metadata'],outputs={})
    with pytest.raises(ValueError):validate_loaded_identity(spec,value)


@pytest.mark.parametrize('field,value,reason',[
    ('rss_bytes',4*2**30+1,'rss_limit'),('free_bytes',15*2**30-1,'storage_limit'),
    ('output_bytes',8*2**20+1,'output_limit'),('rss_bytes',None,'resource_unknown')])
def test_fixed_compatibility_resource_stop(native_tree,tmp_path,field,value,reason):
    p=prepare_native_inputs(native_tree)
    def monitor(pid):
        sample=healthy_monitor(pid)
        if pid:sample[field]=value
        return sample
    result=run(p,tmp_path/'probe',monitor=monitor)
    assert not result['complete'] and result['runtime']['stop_reason']==reason
    assert result['runtime']['counts']['unknown_attempts']==1
    assert not multiprocessing.active_children()


def test_outer_deadline_includes_preflight(native_tree,tmp_path):
    p=prepare_native_inputs(native_tree)
    result=run(p,tmp_path/'probe',clock=lambda:601.,started_monotonic=0.)
    assert not result['complete'] and result['runtime']['stop_reason']=='timeout'
    assert result['runtime']['counts']['scope_load_attempts']==0


def test_cancellation_preserves_dispatched_unknown(native_tree,tmp_path):
    p=prepare_native_inputs(native_tree);root=tmp_path/'probe'
    def cancelled():
        if not (root/'runtime.json').exists():return False
        return any(x['kind']=='scope_image' and x['status']=='reserved'
            for x in json.loads((root/'runtime.json').read_bytes())['events'])
    result=run(p,root,scope_factory=SlowScope,cancelled=cancelled)
    assert not result['complete'] and result['runtime']['stop_reason']=='cancelled'
    assert result['runtime']['counts']['unknown_attempts']==1
    before={x.name:x.read_bytes() for x in root.iterdir()}
    with pytest.raises(ValueError):run(p,root)
    assert before=={x.name:x.read_bytes() for x in root.iterdir()}


@pytest.mark.parametrize('scope,reason',[(BadVectorScope,'invalid_score'),(BadCloseScope,'producer_cleanup_unknown')])
def test_malformed_and_cleanup_failures_stop_without_retry(native_tree,tmp_path,scope,reason):
    p=prepare_native_inputs(native_tree);result=run(p,tmp_path/'probe',scope_factory=scope)
    assert not result['complete'] and result['runtime']['stop_reason']==reason
    assert result['runtime']['counts']['fold_load_attempts']==0
    assert b'secret' not in b''.join(x.read_bytes() for x in (tmp_path/'probe').iterdir())
    assert not multiprocessing.active_children()


@pytest.mark.parametrize('name',['inputs.json','arrivals.jsonl','evidence.jsonl','runtime.json','manifest.json'])
def test_completed_tamper_is_never_repaired(native_tree,tmp_path,name):
    p=prepare_native_inputs(native_tree);root=tmp_path/'probe';run(p,root)
    with (root/name).open('ab') as stream:stream.write(b' ')
    before={x.name:x.read_bytes() for x in root.iterdir()}
    with pytest.raises(ValueError):run(p,root,scope_factory=forbid,fold_factory=forbid)
    assert before=={x.name:x.read_bytes() for x in root.iterdir()}


def test_native_constructor_refuses_unbound_fold_before_heavy_import(native_tree,monkeypatch):
    import leaflab.selective.native_compatibility as module
    p=prepare_native_inputs(native_tree);b=json.loads(p.bindings_json)
    record=dict(legacy_root=b['legacy_root'],input_sha256=p.input_sha256,runtime=b['runtime'],
        limits=COMPATIBILITY_LIMITS,scope_pins=b['scope'],fold_bindings=b['folds'])
    monkeypatch.setattr(module,'COMPATIBILITY_ADMISSIONS',(canonical(record),))
    spec=dict(kind='fold',fold=0,legacy_root=b['legacy_root'],runtime=b['runtime'],scope=b['scope'],
        input_sha256=p.input_sha256,admission=record,binding=json.loads(json.dumps(b['folds'][0])))
    spec['binding']['metadata']['checkpoint_sha256']='0'*64
    with pytest.raises(ValueError,match='compatibility_binding'):module.FoldCompatibilitySession(spec)


def test_partial_flag_cannot_promote_to_complete(native_tree,tmp_path):
    p=prepare_native_inputs(native_tree);root=tmp_path/'probe'
    run(p,root,fold_factory=WrongFold)
    path=root/'manifest.json';m=json.loads(path.read_bytes());m['complete']=True
    path.write_bytes((canonical(m)+'\n').encode())
    before={x.name:x.read_bytes() for x in root.iterdir()}
    with pytest.raises(ValueError):run(p,root,scope_factory=forbid,fold_factory=forbid)
    assert before=={x.name:x.read_bytes() for x in root.iterdir()}


def test_base_modules_never_import_heavy_or_network_packages():
    import ast
    from leaflab.selective import native_compatibility,native_inputs
    forbidden={'torch','torchvision','open_clip','PIL','numpy','httpx','requests','socket'}
    for module in (native_compatibility,native_inputs):
        tree=ast.parse(Path(module.__file__).read_text())
        for node in tree.body:
            if isinstance(node,ast.Import):assert not {x.name.split('.')[0] for x in node.names}&forbidden
            elif isinstance(node,ast.ImportFrom):assert (node.module or '').split('.')[0] not in forbidden


def test_original_fold_wrapper_cpu_device_and_annotation_boundary(native_tree,monkeypatch):
    import sys
    from types import ModuleType,SimpleNamespace
    import leaflab.selective.native_compatibility as module
    p=prepare_native_inputs(native_tree);b=json.loads(p.bindings_json);binding=b['folds'][0]
    record=dict(legacy_root=b['legacy_root'],input_sha256=p.input_sha256,runtime=b['runtime'],
        limits=COMPATIBILITY_LIMITS,scope_pins=b['scope'],fold_bindings=b['folds'])
    monkeypatch.setattr(module,'COMPATIBILITY_ADMISSIONS',(canonical(record),))
    spec=dict(kind='fold',fold=0,legacy_root=b['legacy_root'],runtime=b['runtime'],scope=b['scope'],
        input_sha256=p.input_sha256,admission=record,binding=binding)
    torch=ModuleType('torch');threads=[7]
    torch.get_num_threads=lambda:threads[0]
    torch.set_num_threads=lambda n:threads.__setitem__(0,n)
    native=ModuleType('experiments.leaf_reference.cross_source_train');calls=[]
    def load(path,*,device):
        assert device=='cpu' and path==binding['checkpoint_path'] and threads[0]==2
        return object(),json.loads(json.dumps(binding['metadata']))
    def predict(model,records,metadata,device,deadline):
        assert device.type=='cpu' and len(records)==1 and metadata==binding['metadata']
        item=records[0]['item'];calls.append(item['image_id'])
        return [dict(item,labels=metadata['labels'],fold=0,arm='cross_source',synthetic=False,
            probabilities=[.5,.25,.25],predicted_label='early_blight')],.01
    native.load_cross_source=load;native._predict=predict;native._device=lambda x:SimpleNamespace(type=x)
    monkeypatch.setitem(sys.modules,'torch',torch)
    monkeypatch.setitem(sys.modules,'experiments.leaf_reference.cross_source_train',native)
    row=next(r for r in p.panel.rows if r.sample_id==p.compatibility_ids[0])
    item=json.loads(row.original_item_json)
    original=dict(item=item,scope='U',path=str(Path(p.image_root)/item['image_path']))
    with module.FoldCompatibilitySession(spec) as session:
        assert session.identity()==binding['metadata']
        result=session.predict(original,deadline=600.)
        assert set(result)=={'probabilities','predicted_label','identity'}
    assert calls==[row.sample_id] and threads==[7]


def test_load_failure_and_known_image_failure_remain_distinct(native_tree,tmp_path):
    p=prepare_native_inputs(native_tree)
    failed=run(p,tmp_path/'load',scope_factory=FailingScope)
    assert not failed['complete'] and failed['runtime']['counts']['unknown_attempts']==1
    result=run(p,tmp_path/'decode',scope_factory=FailedImageScope)
    assert not result['complete'] and result['runtime']['counts']['image_failed']==1
    assert result['runtime']['counts']['image_completed']==0
    assert result['runtime']['counts']['fold_load_attempts']==0
    assert sum(x['scope_status']=='failed' for x in result['evidence'])==1
    assert all(x['cosines'] is None for x in result['evidence'])
    assert b'secret' not in b''.join(x.read_bytes() for x in (tmp_path/'load').iterdir())


def test_failed_predictor_stops_before_another_fold_or_sample(native_tree,tmp_path):
    p=prepare_native_inputs(native_tree)
    result=run(p,tmp_path/'predict',fold_factory=FailedPredictFold)
    assert not result['complete'] and result['runtime']['stop_reason']=='specialist_failed'
    assert result['runtime']['counts']['fold_load_attempts']==1
    assert result['runtime']['counts']['specialist_attempts']==1
    assert result['runtime']['counts']['specialist_failed']==1
    assert result['runtime']['counts']['unknown_attempts']==0
    assert result['runtime']['cleanup_events'][-1]['producer_close_acknowledged'] is True


def test_public_prepare_and_check_do_not_import_models(native_tree,tmp_path,monkeypatch,capsys):
    import builtins
    original=builtins.__import__
    def guarded(name,*args,**kwargs):
        assert name.split('.')[0] not in {'torch','torchvision','open_clip','PIL','numpy','socket','httpx','requests'}
        return original(name,*args,**kwargs)
    monkeypatch.setattr(builtins,'__import__',guarded)
    root=tmp_path/'panel'
    assert main(['prepare','--legacy-root',str(native_tree),'--output',str(root)])==0
    before={p.name:p.read_bytes() for p in root.iterdir()}
    assert main(['check','--legacy-root',str(native_tree),'--preparation',str(root)])==0
    assert '"native_execution":false' in capsys.readouterr().out
    assert before=={p.name:p.read_bytes() for p in root.iterdir()}


def test_original_runner_defaults_remain_scientific_not_compatibility_limits():
    from inspect import signature
    from leaflab.selective.validation_runner import _Session,_guard,_worker,LIMITS
    assert signature(_Session).parameters['worker_target'].default is _worker
    assert signature(_Session).parameters['limits'].default is LIMITS
    assert signature(_guard).parameters['limits'].default is LIMITS
    assert LIMITS['total_seconds']==7200 and LIMITS['output_bytes']==512*2**20
    assert COMPATIBILITY_LIMITS['total_seconds']==600 and COMPATIBILITY_LIMITS['output_bytes']==8*2**20


def test_public_prepare_conflict_is_sanitized_and_does_not_repair(native_tree,tmp_path):
    root=tmp_path/'panel'
    assert main(['prepare','--legacy-root',str(native_tree),'--output',str(root)])==0
    (root/'bindings.json').write_bytes(b'conflicting existing bytes')
    before={p.name:p.read_bytes() for p in root.iterdir()}
    assert main(['prepare','--legacy-root',str(native_tree),'--output',str(root)])==3
    assert before=={p.name:p.read_bytes() for p in root.iterdir()}


def test_public_generated_terminal_failure_cannot_exit_zero(native_tree,tmp_path,monkeypatch):
    import leaflab.selective.native_compatibility as module
    from leaflab.selective.native_inputs import write_preparation
    p=prepare_native_inputs(native_tree);b=json.loads(p.bindings_json)
    preparation=tmp_path/'panel';output=tmp_path/'probe';write_preparation(preparation,p)
    record=dict(preparation_root=str(preparation),output_root=str(output),operator='generated-test-only',
        legacy_root=b['legacy_root'],input_sha256=p.input_sha256,runtime=b['runtime'],limits=COMPATIBILITY_LIMITS,
        input_sha256s=b['input_sha256s'],compatibility_ids=list(p.compatibility_ids),scope_pins=b['scope'],
        fold_bindings=b['folds'],runner_source_sha256s=json.loads(p.panel.input_json)['runner_source_sha256s'],
        bank=json.loads(p.panel.input_json)['bank'])
    monkeypatch.setattr(module,'COMPATIBILITY_ADMISSIONS',(canonical(record),))
    monkeypatch.setattr(module,'ScopeCompatibilitySession',FailedImageScope)
    monkeypatch.setattr(module,'FoldCompatibilitySession',FakeFold)
    monkeypatch.setattr(module,'sample_resources',lambda *a:healthy_monitor(None))
    assert main(['run','--legacy-root',str(native_tree),'--preparation',str(preparation),'--output',str(output)])==4
    runtime=json.loads((output/'runtime.json').read_bytes())
    assert runtime['counts']['image_failed']==1 and runtime['counts']['fold_load_attempts']==0
    assert main(['run','--legacy-root',str(native_tree),'--preparation',str(preparation),'--output',str(output)])==3
    wrong=tmp_path/'another-probe'
    assert main(['run','--legacy-root',str(native_tree),'--preparation',str(preparation),'--output',str(wrong)])==3
    assert not wrong.exists()


def test_exact_issued_record_is_retained_and_substitution_refuses(native_tree,tmp_path):
    p=prepare_native_inputs(native_tree);root=tmp_path/'probe'
    issued=dict(operator='generated-owner',output_root=str(root),declared='only this generated run')
    result=run(p,root,admission=issued)
    assert result['complete']
    assert json.loads((root/'inputs.json').read_bytes())['compatibility_admission']==issued
    before={x.name:x.read_bytes() for x in root.iterdir()}
    with pytest.raises(ValueError):run(p,root,admission=dict(issued,operator='substituted'),scope_factory=forbid)
    assert before=={x.name:x.read_bytes() for x in root.iterdir()}


def mutate_arrival(arrivals,mutation):
    target=next(row for row in arrivals if row['fold']==0)
    if mutation=='extra':target['unbound_reference']='generated:wrong'
    elif mutation=='missing':target.pop('scope_reason')
    else:target['fold']=False


@pytest.mark.parametrize('complete',[True,False])
@pytest.mark.parametrize('mutation',['extra','missing','boolean_fold'])
def test_closed_typed_arrival_refuses_complete_and_partial(native_tree,tmp_path,complete,mutation):
    from copy import deepcopy
    from leaflab.selective.native_compatibility import _validate
    p=prepare_native_inputs(native_tree);result=run(p,tmp_path/'probe')
    arrivals=deepcopy(result['arrivals']);runtime=deepcopy(result['runtime'])
    runtime['complete']=complete
    mutate_arrival(arrivals,mutation)
    with pytest.raises(ValueError):_validate(p,arrivals,result['evidence'],runtime,complete)


@pytest.mark.parametrize('mutation',['extra','missing','boolean_fold'])
def test_hash_valid_copied_reuse_still_requires_closed_typed_arrival(native_tree,tmp_path,mutation):
    import shutil
    from leaflab.selective.validation_outputs import jsonl,encoded
    from leaflab.selective.validation_inputs import sha
    p=prepare_native_inputs(native_tree);original=tmp_path/'original';run(p,original)
    copy=tmp_path/'copied';shutil.copytree(original,copy)
    arrivals=[json.loads(line) for line in (copy/'arrivals.jsonl').read_bytes().splitlines()]
    mutate_arrival(arrivals,mutation)
    raw=jsonl(arrivals);(copy/'arrivals.jsonl').write_bytes(raw)
    manifest=json.loads((copy/'manifest.json').read_bytes())
    manifest['output_hashes']['arrivals.jsonl']=sha(raw)
    manifest['output_bytes']['arrivals.jsonl']=len(raw)
    (copy/'manifest.json').write_bytes(encoded(manifest))
    assert sha((copy/'arrivals.jsonl').read_bytes())==manifest['output_hashes']['arrivals.jsonl']
    before={x.name:x.read_bytes() for x in copy.iterdir()}
    with pytest.raises(ValueError):
        run(p,copy,scope_factory=forbid,fold_factory=forbid,read_image=forbid,monitor=forbid,cancelled=forbid)
    assert before=={x.name:x.read_bytes() for x in copy.iterdir()}
