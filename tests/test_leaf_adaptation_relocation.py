import copy
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import pytest
import torch


def api():
    try:return importlib.import_module('experiments.leaf_adaptation_rental.relocation')
    except ModuleNotFoundError:pytest.fail('explicit relocation helper absent')


def fixture(tmp_path, monkeypatch):
    from experiments.leaf_adaptation import train
    from experiments.leaf_refinement import assets
    spec=importlib.util.spec_from_file_location('tiny_relocation',Path(__file__).parent/'leaf_adaptation/adaptation_fixtures.py')
    tiny=importlib.util.module_from_spec(spec);spec.loader.exec_module(tiny)
    authority,local,_=tiny.generated_authority(tmp_path)
    record={'synthetic_fixture':True,'source_root':'/original/source','weights_path':'/original/weights'}
    original=json.dumps(record).encode();record.update(source_root='/local/source',weights_path='/local/weights')
    local.write_text(json.dumps(record));sha=hashlib.sha256(original).hexdigest()
    calls=[]
    def loader(_):calls.append(True);return tiny.encoder(),{'synthetic_fixture':True}
    monkeypatch.setattr(assets,'load_encoder',loader)
    model=train.build_model(tiny.encoder(),seed=train.protocol.BASE_SEED,engineering=True)
    metadata=train._metadata(authority,sha,{'synthetic_fixture':True},model,'R',0,'cuda')
    metadata['training_losses']=[1.]*50
    payload=dict(schema_version=1,metadata=metadata,authority=authority,state_dict=copy.deepcopy(model.state_dict()))
    return original,local,sha,payload,calls


def test_old_refusal_and_explicit_relocation_preserves_payload(tmp_path,monkeypatch):
    mod=api();original,local,sha,payload,calls=fixture(tmp_path,monkeypatch)
    from experiments.leaf_adaptation.train import _restore
    with pytest.raises(ValueError,match='base admission changed'):_restore(local,payload)
    assert not calls
    before=copy.deepcopy(payload['metadata'])
    model=mod.restore_relocated(original,local,payload,original_admission_sha256=sha)
    assert payload['metadata']==before and not model.training
    assert model.anchor_sha256==before['anchor_sha256']
    assert all(torch.equal(v,payload['state_dict'][k]) for k,v in model.state_dict().items())


@pytest.mark.parametrize('bad',['admission','weights','original','binding','recipe','producer','anchor','frozen','nonfinite','shape','extra'])
def test_relocated_refuses_tamper(tmp_path,monkeypatch,bad):
    mod=api();original,local,sha,payload,calls=fixture(tmp_path,monkeypatch)
    if bad in ('admission','weights'):
        record=json.loads(local.read_text());record['license' if bad=='admission' else 'weights_sha256']='changed';local.write_text(json.dumps(record))
    if bad=='original':original+=b' '
    if bad=='binding':payload['metadata']['admission_sha256']='0'*64
    if bad=='recipe':payload['metadata']['recipe']['epochs']=1
    if bad=='producer':payload['metadata']['producer_sha256']={}
    if bad=='anchor':payload['metadata']['anchor_sha256']='0'*64
    if bad=='frozen':payload['state_dict']['encoder.cls_token'].add_(1)
    if bad=='nonfinite':payload['state_dict']['encoder.norm.weight'][0]=float('nan')
    if bad=='shape':payload['state_dict']['encoder.norm.weight']=torch.ones(3)
    if bad=='extra':payload['state_dict']['foreign']=torch.ones(1)
    with pytest.raises(ValueError):mod.restore_relocated(original,local,payload,original_admission_sha256=sha)
    if bad in ('admission','weights','original','binding'):assert not calls


def test_original_strict_validation_tail_is_structurally_identical():
    import ast
    import inspect
    from experiments.leaf_adaptation.train import _restore
    def branch(function):
        body=ast.parse(inspect.getsource(function)).body[0].body
        start=next(i for i,n in enumerate(body) if isinstance(n,ast.If)
            and "metadata.get('device')" in ast.unparse(n.test))
        end=next(i for i,n in enumerate(body) if isinstance(n,ast.Expr)
            and ast.unparse(n.value)=='model.check_invariants()')
        tree=ast.Module(body=body[start:end+1],type_ignores=[])
        for node in ast.walk(tree):
            if isinstance(node,ast.Name) and node.id=='original_admission_sha256':node.id='admission_sha'
        return ast.dump(tree,include_attributes=False)
    assert branch(_restore)==branch(api().restore_relocated)


def test_local_weight_integrity_failure_propagates(tmp_path,monkeypatch):
    mod=api();original,local,sha,payload,_=fixture(tmp_path,monkeypatch)
    from experiments.leaf_refinement import assets
    def invalid(_):raise ValueError('encoder weight integrity mismatch')
    monkeypatch.setattr(assets,'load_encoder',invalid)
    with pytest.raises(ValueError,match='encoder weight integrity mismatch'):
        mod.restore_relocated(original,local,payload,original_admission_sha256=sha)
