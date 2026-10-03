import importlib
import importlib.util
from pathlib import Path
import pytest


def api():
    try:return importlib.import_module('experiments.leaf_dino_followup.cpu')
    except ModuleNotFoundError:pytest.fail('fixed CPU followup tool absent')


def authority(tmp_path):
    spec=importlib.util.spec_from_file_location('cpu_followup_tiny',Path(__file__).parents[1]/'leaf_adaptation/adaptation_fixtures.py')
    tiny=importlib.util.module_from_spec(spec);spec.loader.exec_module(tiny)
    return tiny.generated_authority(tmp_path)


def test_fixed_panel_is_two_minimum_ids_per_cell(tmp_path):
    mod=api();a,_,_=authority(tmp_path);panel=mod.select_panel(a)
    assert len(panel)==12 and len({r['image_id'] for r in panel})==12
    for source in ('plantvillage','plantseg'):
        for label in ('early_blight','late_blight','leaf_mold'):
            expected=sorted(r['image_id'] for r in a['records'] if r['dataset_id']==source and r['label_id']==label)[:2]
            assert [r['image_id'] for r in panel if r['dataset_id']==source and r['label_id']==label]==expected


@pytest.mark.parametrize('bad',['disabled','existing','time'])
def test_refuses_without_loading_model(tmp_path,monkeypatch,bad):
    mod=api();a,admission,images=authority(tmp_path);out=tmp_path/'cpu.json';calls=[]
    monkeypatch.setattr(mod,'load_adapted',lambda *a:calls.append(True))
    if bad=='existing':out.write_text('old')
    with pytest.raises(ValueError):mod.measure_cpu(a,admission,images,tmp_path/'fit',out,
        max_seconds=0 if bad=='time' else 60,execute=bad!='disabled')
    assert not calls


@pytest.mark.parametrize('processor',['generated CPU',''])
def test_fixed_warmups_two_passes_no_accuracy_and_context_restored(tmp_path,monkeypatch,processor):
    import torch
    from experiments.leaf_refinement.assets import digest
    mod=api();a,admission,images=authority(tmp_path);calls=[]
    monkeypatch.setattr(mod.platform,'processor',lambda:processor)
    class Model(torch.nn.Module):
        def __init__(self):super().__init__();self.head=torch.nn.Linear(3,3)
        def forward(self,x):calls.append(torch.is_grad_enabled());return self.head(x.mean((2,3)))
    receipt=dict(stage='final',job_id='final-20260926-R',arm='R',base_seed=20260926,actual_seed=20260926,fold=None,
        authority_sha256=digest(a),fit_image_ids=sorted(r['image_id'] for r in a['records']),held_image_ids=[],adapted_bytes=123,
        outputs={'adapted.pt':'a'*64},complete=True)
    monkeypatch.setattr(mod,'load_adapted',lambda *args:(Model().eval(),receipt))
    threads=torch.get_num_threads();out=tmp_path/'cpu.json'
    result=mod.measure_cpu(a,admission,images,tmp_path/'fit',out,max_seconds=60,execute=True)
    assert len(calls)==60 and not any(calls)
    assert result['warmup_calls']==12 and len(result['end_to_end_ms']['raw'])==24
    assert len(result['model_only_ms']['raw'])==24 and result['accuracy_measured'] is False
    assert torch.get_num_threads()==threads and out.exists()
    assert result['environment']['processor']==(processor or 'unavailable')
