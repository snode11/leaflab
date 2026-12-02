"""Only generated metadata/tensors; the real benchmark is separately authorized."""
import importlib.util
from pathlib import Path
import pytest

SCRIPT=Path(__file__).resolve().parents[2]/'outputs/leaf_adaptation/followup_laptop_b_20260926/benchmark_b.py'


def api():
    assert SCRIPT.exists(),'explicit B benchmark absent'
    spec=importlib.util.spec_from_file_location('b_benchmark',SCRIPT)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod


@pytest.mark.parametrize('bad',['disabled','existing','bound','authority','panel'])
def test_benchmark_refuses_before_model_or_pixels(tmp_path,monkeypatch,bad):
    from experiments.leaf_refinement.assets import digest
    mod=api();a={'records':[]};panel=[{'image_id':str(i)} for i in range(12)]
    monkeypatch.setattr(mod,'SOURCE_AUTHORITY_SHA256',digest(a))
    monkeypatch.setattr(mod,'PANEL_SHA256',digest(panel))
    monkeypatch.setattr(mod,'select_panel',lambda value:panel)
    calls=[];monkeypatch.setattr(mod,'PlainDinoCore',lambda *a,**k:calls.append('model'))
    output=tmp_path/'cpu.json'
    if bad=='existing':output.write_text('old')
    if bad=='authority':a['foreign']=True
    if bad=='panel':panel[0]['image_id']='foreign'
    with pytest.raises(ValueError):mod.run_benchmark(a,'/a','/images','/fit',output,
        execute=bad!='disabled',max_seconds=0 if bad=='bound' else 180)
    assert not calls


def test_fixed_primary_b_identity_and_panel_contract():
    mod=api()
    assert mod.JOB_ID=='final-20260926-B'
    assert mod.CHECKPOINT_SHA256=='316147c9fcc06f9eaaec3e3bb840b10f0faae86311652267b32938ef84782da6'
    assert mod.PANEL_SHA256=='f268647e37061abe9422666a16daaa344e3b37f886d75e9a82b29ab96dd70b3a'
