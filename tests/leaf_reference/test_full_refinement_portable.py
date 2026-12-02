"""Full packaged public producers; only the heavyweight Qwen loader is replaced."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import time

import pytest


def test_full_archive_real_producers_detached_in_fresh_directory(tmp_path):
    from experiments.leaf_reference import investigator_package as base_package
    from experiments.leaf_reference import investigator_rental as core
    from experiments.leaf_reference import full_refinement_package as full
    from experiments.leaf_reference import full_refinement_rental as runner
    repo=Path(__file__).resolve().parents[2]
    base_root=tmp_path/'base-input'
    from tests.leaf_reference._support.investigator_rental import generated_root
    generated_root(base_root)
    for name,raw in base_package._code_files(repo).items():
        if name.endswith('/recipe.json'): continue
        path=base_root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    originals={str(p.relative_to(base_root)):dict(bytes=p.stat().st_size,sha256=core.digest(p))
               for p in base_root.rglob('*') if p.is_file()}
    core.write_json(base_root/'KIT_MANIFEST.json',dict(schema_version=1,root=full.BASE_ROOT,files=originals))
    base_archive=tmp_path/'base.tar.gz'
    with tarfile.open(base_archive,'w:gz') as bundle:
        for name in (*originals,'KIT_MANIFEST.json'):
            bundle.add(base_root/name,arcname=full.BASE_ROOT+'/'+name,recursive=False)
    core.write_json(str(base_archive)+'.json',dict(root=full.BASE_ROOT,bytes=base_archive.stat().st_size,
        sha256=core.digest(base_archive),member_count=len(originals)+1,
        kit_manifest_sha256=core.digest(base_root/'KIT_MANIFEST.json')))
    code=tmp_path/'code'
    for name,raw in full.collect_code(repo).items():
        path=code/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    leaf=code/'experiments/leaf_reference'
    # This append exists ONLY in the temporary fixture; production has no fake switch.
    runtime=leaf/'qwen8_runtime.py'
    with runtime.open('a') as stream:
        stream.write('''
def _generated_loader(snapshot, *, trainable=False, seed=20260921):
    import torch
    model=torch.nn.Module()
    model.register_parameter('base',torch.nn.Parameter(torch.ones(2),requires_grad=False))
    model.register_parameter('adapter',torch.nn.Parameter(torch.zeros(3),requires_grad=trainable))
    runtime=Qwen8Runtime(model,None,trainable_names=('adapter',) if trainable else ())
    runtime.loss=lambda image,answer: torch.nn.functional.cross_entropy(model.adapter[None],torch.tensor([LABELS.index(answer)]))
    runtime.generate=lambda image: LABELS[0]
    return runtime
Qwen8Runtime.from_local=staticmethod(_generated_loader)
''')
    core.write_json(leaf/'full_refinement_rental/recipe.json',dict(schema_version=1,synthetic=True,
        qwen8=dict(epochs=3,seed=20260921)))
    assets=tmp_path/'assets';assets.mkdir()
    from tests.leaf_reference._support.full_refinement_assets import fixture as snapshot_fixture
    _,snapshot,pins=snapshot_fixture(assets)
    (leaf/'full_refinement_rental/qwen8_snapshot.json').write_bytes(pins.read_bytes())
    archive=tmp_path/'portable.tar.gz'
    full.build_full_kit(base_archive,code,archive)
    full.verify_full_archive(archive)
    fresh=tmp_path/'fresh';fresh.mkdir()
    with tarfile.open(archive) as bundle: bundle.extractall(fresh,filter='data')
    root=fresh/full.ROOT
    base_root.rename(tmp_path/'original-input-retired')
    env=dict(os.environ,PYTHONPATH='',PYTHONDONTWRITEBYTECODE='1')
    command=[sys.executable,'-m','experiments.leaf_reference.full_refinement_rental']
    arguments=['--root',str(root),'--snapshot',str(snapshot),'--device','cpu',
               '--started-at',str(time.time()),'--hourly-rate','.8','--spent-usd','20','--max-hours','.15']
    launch=subprocess.run(command+['launch']+arguments,cwd=root,env=env,capture_output=True,text=True,timeout=20)
    assert launch.returncode==0,launch.stdout+launch.stderr
    receipt=json.loads(launch.stdout)
    assert os.getsid(receipt['pid'])==receipt['pid']
    end=time.time()+120
    completed=root/'full_state/completion.json'
    while time.time()<end and not completed.exists():
        state=root/'full_state/state/queue-state.json'
        if state.exists() and json.loads(state.read_text())['status']=='failed':
            diagnostics='\n'.join(p.read_text() for p in (root/'full_state/state').glob('*.log'))
            pytest.fail(state.read_text()+'\n'+diagnostics)
        time.sleep(.1)
    assert completed.exists(),Path(receipt['log']).read_text()
    result=runner.verify_results(root/'full_refinement_results.tar.gz')
    assert result['members'].count('investigator_results.tar.gz')==1
    assert 'full_state/qwen8_results/fit/selected.pt' in result['members']
    assert not any('last.pt' in p or 'safetensors' in p for p in result['members'])
    for scope,count in [('validation',6),('external',9)]:
        for condition in ('qwen8b_pretrained','qwen8b_lora'):
            report=json.loads((root/f'full_state/qwen8_results/{scope}-{condition}/metrics.json').read_text())
            assert report['complete'] and report['population_count']==count
            assert report['condition']==condition and report['synthetic'] is True
            if condition.endswith('lora'): assert report['baseline_complete'] is True
