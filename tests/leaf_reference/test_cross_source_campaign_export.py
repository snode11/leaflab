import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import tarfile

import pytest


def module():
    name = 'experiments.leaf_reference.cross_source_campaign_export'
    assert importlib.util.find_spec(name), 'complete campaign exporter missing'
    return importlib.import_module(name)


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fixture(root):
    m = module(); run = root/'run'; run.mkdir()
    source, target = root/'source.json', root/'heldout.json'
    write(source, {'synthetic': True, 'items': []}); write(target, {'synthetic': True, 'items': []})
    outputs = {}
    for arm, seed, fold, directory in m.fit_layout():
        fit = run/directory
        for name in ('selected.pt', 'history.json', 'held_predictions.jsonl'):
            write(fit/name, {'fixture': name, 'arm': arm, 'seed': seed, 'fold': fold})
        write(fit/'receipt.json', dict(complete=True, synthetic=True, arm=arm, fold=fold,
            method_id='leaf_cross_source_fit_v1', config={'seed': seed},
            source_manifest_sha256=digest(source),
            outputs={name:digest(fit/name) for name in ('selected.pt','history.json','held_predictions.jsonl')},
            selected_checkpoint_sha256=digest(fit/'selected.pt')))
    for name in m.required_prediction_files(): write(run/name, {'fixture': name})
    for name in ('profile.json','queue.json','queue-state.json','cpu-benchmarks.json','evaluation/report.json'):
        write(run/name, {'fixture': name})
    for path in run.rglob('*'):
        if path.is_file(): outputs[path.relative_to(run).as_posix()] = digest(path)
    write(run/'ready-for-export.json', dict(schema_version=1,method_id=m.METHOD_ID,complete=True,
        synthetic=True,completed_fits=24,prediction_streams=12,source_manifest_sha256=digest(source),
        heldout_manifest_sha256=digest(target),outputs=outputs,
        code_sha256s={name:hashlib.sha256(raw).hexdigest() for name,raw in
            m.source_closure(Path(__file__).resolve().parents[2]).items()}))
    return run, source, target


def test_export_has_every_checkpoint_and_no_redundant_assets(tmp_path):
    m=module(); run,source,target=fixture(tmp_path)
    (run/'unused.pth').write_bytes(b'never export base weights')
    (run/'noisy.log').write_text('never export logs')
    archive=tmp_path/'results.tar.gz'
    receipt=m.export_campaign(run,source,target,archive)
    checked=m.verify_campaign_archive(archive)
    assert checked['verified'] and checked['selected_checkpoints']==24 and checked['prediction_streams']==12
    assert receipt['archive_bytes']==archive.stat().st_size
    with tarfile.open(archive) as bundle:
        names=bundle.getnames()
        assert 'inputs/source.json' in names and 'inputs/heldout.json' in names
        assert 'code/experiments/leaf_reference/cross_source_train.py' in names
        assert not any(name.endswith(('.log','.pth')) for name in names)
    with pytest.raises(ValueError,match='fresh|exists'):
        m.export_campaign(run,source,target,archive)


@pytest.mark.parametrize('damage', ['missing','changed','escape','seed','authority','code'])
def test_export_refuses_incomplete_changed_or_misbound_campaign(tmp_path,damage):
    m=module(); run,source,target=fixture(tmp_path)
    ready=run/'ready-for-export.json'; doc=json.loads(ready.read_text())
    if damage=='missing': (run/'frozen/final/selected.pt').unlink()
    elif damage=='changed': (run/'frozen/final/selected.pt').write_bytes(b'changed')
    elif damage=='escape': doc['outputs']['../outside.txt']='a'*64; write(ready,doc)
    elif damage=='authority': write(source, {'synthetic':True,'changed':True})
    elif damage=='code': doc['code_sha256s']={};write(ready,doc)
    else:
        path=run/'frozen/final/receipt.json'; r=json.loads(path.read_text()); r['config']['seed']=7;write(path,r)
        doc['outputs']['frozen/final/receipt.json']=digest(path);write(ready,doc)
    with pytest.raises(ValueError): m.export_campaign(run,source,target,tmp_path/'bad.tar.gz')


def test_tampered_archive_and_insufficient_laptop_space_refused(tmp_path,monkeypatch):
    m=module(); run,source,target=fixture(tmp_path); archive=tmp_path/'results.tar.gz'
    m.export_campaign(run,source,target,archive)
    m.check_backup_space(tmp_path,archive.stat().st_size)
    monkeypatch.setattr(m.shutil,'disk_usage',lambda p:type('Usage',(),{'free':m.HEADROOM})())
    with pytest.raises(ValueError,match='space|headroom'):m.check_backup_space(tmp_path,1)
    archive.write_bytes(archive.read_bytes()+b'changed')
    with pytest.raises(ValueError,match='checksum|size'):m.verify_campaign_archive(archive)


def test_selected_input_symlink_rejected(tmp_path):
    m=module(); run,source,target=fixture(tmp_path)
    path=run/'frozen/final/selected.pt'; moved=tmp_path/'moved.pt';path.rename(moved);path.symlink_to(moved)
    with pytest.raises(ValueError,match='symlink|regular'):m.export_campaign(run,source,target,tmp_path/'bad.tar.gz')
