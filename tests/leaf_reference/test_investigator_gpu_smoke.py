"""Actual generated CPU smoke; no real data, weights or CUDA operation."""
import hashlib
import importlib
import importlib.util
import json

import pytest


def mod():
    name='experiments.leaf_reference.investigator_gpu_smoke'
    assert importlib.util.find_spec(name), 'two-stage GPU engineering smoke missing'
    return importlib.import_module(name)


def test_generated_actual_two_stage_cpu_reload(tmp_path):
    t=mod(); root=tmp_path/'engineering'
    result=t.run_smoke(root,device='cpu')
    assert result['passed'] is True and result['synthetic'] is True
    assert result['training_environment']['device']=='cpu'
    assert result['cpu_reload_passed'] is True
    assert result['checkpoint_sha256']==hashlib.sha256((root/'fit/selected.pt').read_bytes()).hexdigest()
    assert json.loads((root/'engineering_smoke.json').read_text())==result
    doc=json.loads((root/'source.json').read_text()); rows=doc['items']
    assert len(rows)==12 and len({r['image_sha256'] for r in rows})==12
    assert len({r['group_id'] for r in rows})==12
    assert {(r['split'],r['dataset_id'],r['label_id']) for r in rows}=={
        (s,d,l) for s in ('train','validation') for d in ('plantvillage','plantseg') for l in doc['labels']}
    history=json.loads((root/'fit/history.json').read_text())
    assert [(r['stage'],r['epoch']) for r in history['history']]==[('classifier',1),('selector',1)]
    assert history['config']['batch_size']==6 and history['config']['image_size']==64
    before=(root/'engineering_smoke.json').read_bytes()
    with pytest.raises(FileExistsError): t.run_smoke(root,device='cpu')
    assert (root/'engineering_smoke.json').read_bytes()==before


@pytest.mark.parametrize('deadline',[0,float('nan')])
def test_expired_or_nonfinite_deadline_no_success_or_directory(tmp_path,deadline):
    t=mod(); root=tmp_path/'engineering'
    with pytest.raises((TimeoutError,ValueError)):
        t.run_smoke(root,device='cpu',deadline=deadline)
    assert not root.exists()
